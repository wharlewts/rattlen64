"""Absolute event oracle for dp_device. All queue timings are UNPINNED."""
from argparse import ArgumentParser
from collections import Counter
from functools import cache
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = 0x1FF8
LENGTH = [1,2,3,25,26,27,28,51,70,78, 2,2,2,3,3,3,3,2,1,1,2,2,2,2,2,2]
NAMES = [f"sync-{n}" for n in LENGTH[:10]] + [
    "pause-startup", "pause-transfer", "pause-drain", "ack", "xbus-flush", "color-first",
    "color-between", "pipe-only", "partial-rect", "extend-drain", "duplicate-start",
    "duplicate-end-startup", "duplicate-end-drain", "clear-clock",
    "redirect-startup", "redirect-drain"]
FIELDS = ("start end current status clock bufbusy pipebusy tmem mi dp_sync pipe full "
          "commands depth age bits color rects divider mirrors pending").split()
FREEZE = {10:11, 11:25, 12:41}
SERVICE = 42


@cache
def schedule(k):
    # Each triple gives an absolute arrival, retirement and opcode. Other commands
    # consume one two-edge issue slot after all prior syncs retire.
    if k == 15:
        return [(25,25,"C"), (29,71,"P"), (29,113,"F")]
    if k == 16:
        return [(25,67,"P"), (69,69,"C"), (71,113,"F")]
    if k == 18:
        # Initial incomplete rectangle waits at CURRENT. END extends at 35.
        return [(60,60,"R"), (62,104,"P")]
    if k == 19:
        return [(25,67,"F"), (42,109,"F")]
    if k == 24:
        return [(36,78,"F")]
    if k == 25:
        return [(27,69,"P"), (27,111,"F"), (42,153,"F")]
    n = LENGTH[k]
    commands = {13:"FPF", 17:"PP"}.get(k, "P"*(n-1)+"F")
    # Closed service times because the FIFO cannot starve on these lists.
    result = []
    first = SERVICE + (25 if n == 1 else 27)
    for i, op in enumerate(commands):
        stop = min(n, (i//2+1)*2)
        batch = stop - (i//2)*2
        # Batches wait until enough previously admitted commands have retired.
        ready = first + SERVICE*(stop-27) if stop > 26 else 23
        arrived = max(23+2*stop, ready+2*batch)
        result.append((arrived, first + SERVICE*i, op))
    return result


def clock_state(k, t):
    pause = FREEZE.get(k, t+1)
    active = t - max(0, min(7, t-pause))
    frozen = pause <= t < pause+7
    clock = (0xFFFFF0+t) & 0xFFFFFF
    if k == 23 and t >= 40:
        clock = t-40
    return active, frozen, clock


def divider(k, u):
    if k == 24 and 11 <= u < 34:
        return u-11
    if u < 23:
        return u
    if k == 18 and u < 60:
        if u < 25:
            return u-23
        return max(0,u-35) if u < 58 else u-58
    for arrival, _, _ in schedule(k):
        if arrival > u:
            duration = 2*sum(a == arrival for a,_,_ in schedule(k))
            return max(0, u-(arrival-duration))
    return 0


def expected(k, t):
    u, frozen, clock = clock_state(k,t)
    events = schedule(k)
    end = 3 if k == 18 and u >= 35 else 2 if k == 19 and u >= 40 else LENGTH[k]
    fetched = sum(2 if op == "R" else 1 for a,_,op in events if u >= a)
    start = BASE
    if (k == 24 and u >= 11) or (k == 25 and u >= 40):
        start += 8
        fetched += 1 if k == 24 else -1
    retired = [op for _,r,op in events if u >= r]
    queue = [(r,op) for a,r,op in events if a <= u < r]
    bits = sum((op == "F") << i for i,(_,op) in enumerate(queue))
    age = SERVICE-(queue[0][0]-u) if queue else 0
    full, pipe = retired.count("F"), retired.count("P")
    ack = max([a for a in (68,70,152,154) if k == 13 and a <= u], default=-1)
    irq = any(ack < r <= u and op == "F" for _,r,op in events)
    active = u < events[-1][1]
    partial = k == 18 and 25 <= u < 35
    startup = u < 23 or (k == 24 and u < 34) or (k == 18 and 35 <= u < 58)
    dma = fetched < end and not partial
    cmd = active and not startup
    # SyncFull clears the raw busy counters and START_GCLK. Pipe-only
    # completion leaves GCLK set. These are explicit model hypotheses.
    status = (int(k == 14) | (frozen << 1) | ((k in (8,14)) << 2) |
              ((not full) << 3) | (active << 5) | (cmd << 6) |
              ((not active or partial) << 7) | (dma << 8))
    values = (start, BASE+8*end, BASE+8*fetched, status, clock, int(cmd and not full),
              int(active and not full), 0, 8 | (irq << 5), full, pipe, full, len(retired),
              len(queue), age, bits, 0xABCD1234 if "C" in retired else 0, retired.count("R"),
              divider(k,u), 1, 0)
    return dict(zip(FIELDS,values,strict=True))


def ticks():
    for k,n in enumerate(LENGTH):
        for t in range(42*n+151):
            yield k,t


def evaluate(lines):
    results = []
    for (k,t),line in zip(ticks(),lines,strict=True):
        words = line.split()
        if words[:3] != ["dp",str(k),str(t)] or any(not v.isdecimal() for v in words[3:]):
            raise ValueError(f"unexpected row at {k} {t}")
        if t == 0:
            row = dict(case=NAMES[k], samples=0, bad_ticks=0, mismatches=Counter(), first={})
            results.append(row)
        actual = dict(zip(FIELDS,map(int,words[3:]),strict=True))
        want = expected(k,t)
        row["samples"] += 1
        if want != actual:
            row["bad_ticks"] += 1
        for key in FIELDS:
            if actual[key] != want[key]:
                row["mismatches"][key] += 1
                row["first"].setdefault(key, [t,want[key],actual[key]])
    return results


def score(path):
    raw = path.read_bytes()
    witness = (HERE/"dp_device/src/main.rt").read_bytes()
    return dict(witness_sha256=sha256(witness).hexdigest(), trace_sha256=sha256(raw).hexdigest(),
                cases=evaluate(raw.decode("ascii").splitlines()))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    print(json.dumps(score(parser.parse_args().trace), indent=2))
