"""Validate warm model boundary records and keep only timing and control fields."""
from typing import NamedTuple

from audit_pair import require
import drain_ip2 as probe


def record(line, tag, size):
    fields = line.split()
    require(len(fields) == size + 1 and fields[0] == tag
            and all(v.isdigit() for v in fields[1:]), "malformed " + tag)
    return list(map(int, fields[1:]))


def parse(data):
    """Do not keep unrelated scratch registers or boot PCs."""
    windows, events = [[], []], [[], []]
    lines = iter(data.decode("ascii").splitlines())
    last = (-1, -1)
    for line in lines:
        if line.startswith("DT "):
            before = record(line, "DT", 16)
            after = record(next(lines, ""), "DA", 14)
            require(before[:3] == after[:3], "broken before/after pair")
            leg, step = before[:2]
            require(leg in (0, 1), "unknown leg")
            windows[leg].append((before, after))
        else:
            item = record(line, "DV", 19)
            leg, step = item[:2]
            require(leg in (0, 1) and item[-1] == 6*item[4]+3, "wrong VI event")
            events[leg].append([step, *item[3:-1]])
        require((leg, step) >= last, "reordered trace")
        last = (leg, step)
    require([len(entries) for entries in windows] == [384, 384], "wrong trace inventory")
    return windows, events


class Window(NamedTuple):
    step: int
    cycle: int
    half: int
    accept_delta: int
    due_delta: int
    read_cycles: int
    elapsed: int
    count_delta: int
    read: int
    pending_vi: int


def extract(index, records):
    """Four boundaries per window. Return a reduced observation in packet order."""
    group, idx = divmod(index, 24)
    posted = group % 2
    gap = probe.GAPS[idx // 4]
    start = 0x80001000 + 512*idx + 256*posted
    (a, first), (b, store), (c, load), (d, final) = records
    for (before, after), offset in zip(records, (0, 3, 4+gap, 8+gap), strict=True):
        require(before[1] == a[1]+offset and before[2] == start+4*offset, "wrong trial or PC")
        require(before[4] == before[3]*6+3 and after[4] == after[3]*6+3, "clock mismatch")
        require(before[7] == (0xa4040010 if group < 2 else 0xa430000c), "wrong write target")
        require(before[5] == a[5]+(before[3]-a[3]+a[6])//2
                and before[6] == (before[3]-a[3]+a[6]) % 2, "Count timebase")
        require(after[5] == a[5]+(after[3]-a[3]+a[6])//2, "Count advance")
    require(a[8] == b[8] == 0 and store[6] == posted, "unexpected prior write")
    require(first[3] == a[3]+1 and b[3] == a[3]+3 and store[3] == b[3]+1
            and c[3] == b[3]+gap+1 and d[3] == load[3]+3 and final[3] == d[3]+1,
            "unexplained non-read stall")
    require(first[11] == a[5] == final[11] and final[12] == d[5], "wrong MFC0 result")
    if posted:
        require(store[7] >= b[9]+18 and c[8] == int(store[8] > c[4]), "queue inconsistency")
        require(c[10] == (store[8] if c[8] else 0), "changed deadline")
    if idx % 4:
        require(load[6] == 0, "write outstanding after read")
    if idx % 4 == 1:
        require(load[13] & 63 == load[9] & 63, "MI interrupt read differs from post-load state")
    return Window(a[1], a[3], a[6], store[7]-b[4] if posted else 0, store[8]-b[4] if posted else 0,
                  load[3]-c[3], d[3]-a[3], d[5]-a[5], load[13]&63, load[9]&8)


def predict(index, w):
    """Independent service calculation in CPU clocks and 562.5 MHz ticks."""
    group, idx = divmod(index, 24)
    gap, lane = probe.GAPS[idx // 4], idx % 4
    issued = 3 + 6*(w.cycle + 3)
    # Round up the issue tick plus one CPU clock to an MClock.
    accept = 6 + (-(issued+6) % 9) if group % 2 else 0
    due = accept + (108 if group == 1 else 63) if accept else 0
    remain = due - 6*(1+gap)
    wait = max(0, -(-remain//6)) if lane else 0
    edge = int(bool(lane) and (w.cycle + gap + 4 + wait) % 3 == 1)
    service = (0, 14, 14, 21)[lane] + wait + edge
    elapsed = 8 + gap + service
    return accept, due, service+1, elapsed, (elapsed+w.half)//2


def check_windows(windows):
    require(len(windows) == 96, "need 96 trials")
    last = (-1, -1)
    for j in range(96):
        idx = j%4*24 + j//4
        w = Window(*windows[idx])
        require(all(type(v) is int and v >= 0 for v in w) and w.half in (0, 1)
                and w.pending_vi in (0, 8), "invalid sampled fields")
        require(w.step > last[0] and w.cycle > last[1], "wrong trial sequence")
        require(w[3:8] == predict(idx, w), "unexplained Count or service time")
        last = (w.step+8+probe.GAPS[(idx%24)//4], w.cycle+w.elapsed)


def reduce_events(data):
    windows, events = parse(data)
    observed = []
    for records in windows:
        rows = [None]*96
        for j in range(96):
            idx = j%4*24 + j//4
            rows[idx] = list(extract(idx, records[4*j:4*j+4]))
        check_windows(rows)
        observed.append(rows)
    primer = Window(*observed[0][-1])
    end = [primer.step+40, primer.cycle+primer.elapsed+1]
    return dict(primer_end=end, vi=events, windows=observed[1])
