"""Decode private big-endian boot records. Only hashes and summaries may leave scratch."""
from collections import Counter
from hashlib import sha256
from struct import Struct

HEADER = Struct(">4I")
STATE = Struct(">8I")
WORDS = Struct(">1024I")
LIMIT = 20_000_000
COOKIE = 0xAD170014
WR_LEN = 0xFE817000
TAGS = {2: "write", 3: "mmio", 4: "fetch", 5: "mtc0", 6: "reset", 7: "halt",
        8: "cookie_change", 9: "entry", 10: "end", 11: "cookie_lw"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def snapshot(data, offset, tag, step, a, b):
    require(tag in TAGS and offset + 8224 <= len(data), "missing snapshot or unknown tag")
    pc, rsp_pc, status, mem, dram, wr, cookie, size = STATE.unpack_from(data, offset)
    require(size == 4096, "incomplete IMEM")
    bus = data[offset+32:offset+4128]
    rsp = data[offset+4128:offset+8224]
    if tag == 2:
        require(0x04000000 <= a < 0x04040000 and a & 0x1003 == 0x1000 and
                WORDS.unpack(bus)[(a & 4095) // 4] == b, "wrong CPU IMEM write")
    if tag == 4:
        require(a == rsp_pc and a % 4 == 0 and a < 4096 and status & 1 == 0 and
                WORDS.unpack(rsp)[a // 4] == b, "invalid first fetch")
    row = dict(event=TAGS[tag], step=step, a=a, b=b, cpu_pc=pc, rsp_pc=rsp_pc,
               status=status, mem=mem, dram=dram, wr_readback=wr, cookie=cookie,
               bus_sha256=sha256(bus).hexdigest(), rsp_sha256=sha256(rsp).hexdigest())
    if tag == 4:
        row.update(nonzero_bytes=4096-rsp.count(0), bus_word=WORDS.unpack(bus)[a // 4])
    return row, WORDS.unpack(rsp)


def scan(data):
    """Check every retired instruction against the latest live IMEM, including after DMA."""
    rows, counts, first = [], Counter(), []
    offset = last = retired = nonzero = 0
    live = pending = fetch = issue = cpu_halt = None
    while offset < len(data):
        require(offset + 16 <= len(data), "short header")
        tag, step, a, b = HEADER.unpack_from(data, offset)
        offset += 16
        if not last <= step <= LIMIT or (not rows and tag != 6):
            raise ValueError("bad event order")
        last = step
        if tag == 5 and pending is None:
            raise ValueError("MTC0 without retired instruction")
        if pending is not None:
            require((tag, step, a) == pending, "missing retirement side effect")
            if tag == 1:
                require((step, a, b) == fetch, "first fetch changed")
            pending = None
        if tag == 1:
            if a >= 4096 or a % 4 or live[a // 4] != b or fetch is None:
                raise ValueError("retired word differs from IMEM or missing fetch")
            if issue != step:
                raise ValueError("missing or duplicate RSP issue during uninterrupted boot task")
            issue += 1
            retired += 1
            nonzero += b != 0
            if retired <= 4:
                first.append([step, a, b])
            if b >> 21 == 0x204:
                pending = (5, step, (b >> 11) & 15)
        elif tag == 12:
            require(a % 4 == b % 4 == 0 and a + 4 != b, "invalid CPU edge")
        else:
            row, live = snapshot(data, offset, tag, step, a, b)
            offset += 8224
            row["retired"] = retired
            rows.append(row)
            counts[row["event"]] += 1
            if tag == 3 and a == 0x04040010 and b & 3 == 2 and row["status"] & 1:
                cpu_halt = step
            if tag == 4:
                require(fetch is None, "second fetch without halt")
                issue = step
                fetch, pending = (step, a, b), (1, step, a)
            if tag == 7:
                require(fetch is not None and row["status"] & 1 and
                        issue == (step if cpu_halt == step else step+1), "missing final RSP issue")
                fetch = None
            if tag == 10:
                require((fetch is None and row["status"] & 1) or
                        (fetch is not None and not row["status"] & 1 and issue == step+1),
                        "unfinished RSP issue at trace end")
    require(pending is None and rows and rows[0]["step"] == 0 and last == LIMIT and
            rows[-1]["event"] == "end" and counts["reset"] == counts["end"] == 1,
            "incomplete trace")
    return rows, dict(counts=dict(counts), retired=retired, nonzero=nonzero, first=first)


def summarize(data):
    rows, result = scan(data)
    counts = result["counts"]
    require(counts.get("fetch") and counts.get("entry") == 1 and counts.get("write"),
            "missing handoff event")
    selected = []
    requests = []
    for i, row in enumerate(rows):
        event, a, b = row["event"], row["a"], row["b"]
        if event == "fetch":
            prev = rows[i-1]
            require(prev["event"] == "mmio" and prev["a"] == 0x04040010 and
                    prev["step"] == row["step"] and prev["status"] & 1 == 0,
                    "missing unhalt")
            selected.append(prev)
        if event in {"fetch", "entry", "halt", "cookie_lw", "cookie_change"} or (
                event == "mmio" and a in {0x04040008, 0x0404000C, 0x04600008, 0x0460000C}
                or event == "mtc0" and a in {2, 3}):
            selected.append(row)
        if (event, a) in {("mtc0", 3), ("mmio", 0x0404000C)} and b == WR_LEN:
            requests.append(row["step"])
    result["wr_len_steps"] = requests
    result["cookie_seen"] = any(r["cookie"] == COOKIE for r in rows)
    result["events"] = selected
    result["event_count"] = len(rows)
    return result


def divergence(left, right):
    """Identify the first different event, ignoring neither CPU edges nor SP issues."""
    offset = 0
    while offset < min(len(left), len(right)):
        a, b = HEADER.unpack_from(left, offset), HEADER.unpack_from(right, offset)
        width = 16 if a[0] in (1, 12) else 8240
        if a != b or (width > 16 and left[offset:offset+width] != right[offset:offset+width]):
            return dict(offset=offset, dk=list(a), bt=list(b))
        offset += width
    require(len(left) == len(right), "incomplete pair")
    return None
