"""Reduce a digest-checked timeline into timer and startup observations."""
import numpy as np

from stage_order import HERE  # Also registers the existing trace modules.
from witness import PAIR, CONTROL, event, stores, timer, require


def transfers(rows):
    output = []
    for _, step, pc, count, compare in rows[rows[:, 0] == 41].tolist():
        _, insn, _ = event(rows, step, 30)
        _, _, value = event(rows, step, 31)
        _, cycles, before = event(rows, step, 40)
        _, result, cause = event(rows, step, 42)
        reg, op = insn >> 11 & 31, insn >> 21 & 31
        require(insn >> 26 == 16 and reg in (9, 11) and op in (0, 1, 4, 5),
                "unexpected transfer")
        which = "count" if reg == 9 else "compare"
        active = count if reg == 9 else compare
        require(active == (value if op >= 4 else result), "COP0 transfer mismatch")
        output.append(dict(step=step, pc=pc, cycles=cycles, before=before, count=count,
                           compare=compare, cause=cause, register=which, write=op >= 4))
    return output


LIMIT = 23_437_500


def validate_clock(rows, mode, ops):
    require(rows[0].tolist() == [50, 0, 0, 0, 0], "initial Count or Compare")
    require([(r["step"], r["pc"], r["register"]) for r in ops[:2]] ==
            [(2, 0xA4000044, "count"), (3, 0xA4000048, "compare")], "IPL3 transfers")
    require(all(r["write"] and r[r["register"]] == 0 for r in ops[:2]), "IPL3 reset")
    require(not any(r["write"] and r["register"] == "count" for r in ops[2:]),
            "later Count write")
    # The pipeline issues MTC0 for one extra cycle before the write.
    # Count then holds for TIMER_WRITE_CLOCKS. Derive the epoch without fitting data.
    origin = ops[0]["cycles"] + (1 + 2 if mode == "pipeline" else 0)
    period = 1 if mode == "default" else 2
    for r in ops[2:]:
        if not r["write"]:
            require(r["count"] == (r["cycles"] - origin) // period, "Count read epoch")
    for _, _, _, cycles, count in rows[np.isin(rows[:, 0], [51, 54])].tolist():
        require(count == (cycles - origin) // period, "Count checkpoint epoch")


def arithmetic(rows, s, link, count):
    require([event(rows, s+i, 11)[1:] for i in (5, 9, 10)] ==
            [(link+40, 0), (link+36, 0), (link+32, 0)], "time base")
    require(event(rows, s+11, 31)[1:] == (count, 0)
            and event(rows, s+28, 31)[1:] == (count, 0), "time adjustment")
    micros, rate = event(rows, s+53, 31)[1:]
    product = micros * rate
    low, divisor = event(rows, s+73, 31)[1:]
    require((micros, rate, divisor) == (500000, 46875000, 1000000)
            and event(rows, s+53, 30)[1] == 0x01CF001D
            and event(rows, s+73, 30)[1] == 0x01CF001F
            and event(rows, s+59, 34)[2] == product >> 32
            and event(rows, s+60, 34)[2] == low == product & 0xffffffff
            and product // divisor == LIMIT, "guest time conversion")


def failure(rows, key, mode, ops):
    require(len(ops) == 3 and ops[2]["register"] == "count", "unexpected timer setup")
    s = ops[2]["step"]
    w = PAIR[key]
    v = s + 222
    if mode != "pipeline":
        require(v == w.vector, "baseline fault timing")
    arithmetic(rows, s, w.link, ops[2]["count"])
    delay = timer(rows, w._replace(vector=v))
    require(delay["count"] == ops[2]["count"], "Count substitution")
    writes = stores(rows, v, w.link, 8)
    require(len(writes) == 2, "link store count")
    clear = writes[0][1]
    require(clear < s and writes == [[34, clear+4*i, 0x8007102C, w.link+4*i, 0]
                                     for i in range(2)], "link initialization changed")
    require(event(rows, v-7, 11) == (w.epc-28, w.link, 0)
            and event(rows, v-2, 31) == (w.epc-8, 0, w.link | 0x80000000)
            and event(rows, v, 30)[:2] == (w.epc, 0x8DEA0010)
            and event(rows, v, 31)[1] == 0, "null link load")
    require(rows[rows[:, 0] == 53].tolist() == [
        [53, v, w.epc, 0x80000000, 16],
        [53, v+176, w.status_pc, w.status_pc+4, 16]], "vector or sequential EXL")
    return dict(clear=clear, read=ops[2], fault=v, **delay)


def control(rows, key, mode, ops):
    require(not np.any(rows[:, 0] == 53), "control fault")
    link, back, front = CONTROL[key]
    live = rows[(rows[:, 0] == 34) & (rows[:, 4] == (link | 0x80000000))
                & (rows[:, 3] >= link) & (rows[:, 3] < link+8)]
    require(live[:2, 3].tolist() == [link+4, link], "missing sentinel")
    steps = live[:2, 1].tolist()
    require((mode == "pipeline" or steps == [back, front]) and steps[1] < ops[2]["step"],
            "late link initialization")
    namco = key == "neutral"
    pc = 0x8008B8F4 if namco else 0x80323D5C
    test = rows[(rows[:, 0] == 31) & (rows[:, 2] == pc)].tolist()
    require(len(test) == 1, "control time comparison")
    _, step, _, left, right = test[0]
    history = stores(rows[rows[:, 1] >= steps[0]], step, link, 8)
    require(history == live[:2].tolist(), "intervening link write")
    read = [r for r in ops if r["step"] < step][-1]
    count = read["count"]
    require(not read["write"] and read["register"] == "count"
            and (left, right) == ((LIMIT-1, count) if namco else (count, LIMIT)),
            "control operands")
    skip = count >= LIMIT
    require(skip == (namco and mode == "pipeline")
            and event(rows, step+1, 31)[1:] == (int(left < right), 0)
            and event(rows, step+3, 30)[0] == (0x8008B968 if skip else pc+12),
            "control delay branch")
    writes = [r for r in ops[2:] if r["write"]]
    if skip:
        require(not writes, "unexpected timer after bypass")
        return dict(links=steps, read=read, bypass=True)
    compare = writes[0]
    base = ops[ops.index(compare)-1]
    require(base["register"] == "count" and step < base["step"] < compare["step"]
            and compare["compare"] == base["count"] + LIMIT-count, "Compare deadline")
    return dict(links=steps, read=read, bypass=False, ticks=LIMIT-count, compare=compare)


def analyze(path, key, mode, states):
    rows = np.fromfile(path, dtype=">u4").reshape(-1, 5).astype(np.uint32)
    require(np.all(rows[1:, 1] >= rows[:-1, 1]) and rows[-1, 1] == 30000000, "timeline")
    entry = rows[rows[:, 0] == 51].tolist()
    require(len(entry) == 1, "missing entry")
    ops = transfers(rows)
    validate_clock(rows, mode, ops)
    detail = failure(rows, key, mode, ops) if key in PAIR else control(rows, key, mode, ops)
    clocks = rows[rows[:, 0] == 54].tolist()
    require([r[1] for r in clocks] == [10000000, 20000000, 30000000]
            and [r[3] for r in clocks] == [int(s[1]) for s in states], "checkpoint cycles")
    edges = rows[rows[:, 0] == 52].tolist()
    after_boot = [e for e in edges if e[1] > 3]
    if key in CONTROL and mode == "default":
        require(after_boot and after_boot[0][3] == detail["compare"]["compare"]
                and after_boot[0][4] & 0x8000, "missing deadline interrupt")
    else:
        require(not after_boot, "unexpected post-IPL3 IP7")
    return dict(entry=entry[0], reset=ops[:2], transfer_count=len(ops), decision=detail,
                clocks=clocks, interrupts=edges,
                dma=rows[rows[:, 0] == 55].tolist())
