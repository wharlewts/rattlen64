"""Second DP panel. Timing remains UNPINNED."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from dp_device import BASE, FIELDS, schedule

HERE = Path(__file__).resolve().parent
PHASE = [11,25,28,40,80]
ROWS = ["repeat-end", "redirect-frozen", "resume-clear-command", "resume-clear-pipe",
        "resume-clear-both", "flush", "flush-freeze", "clear-frozen", "redirect-live"]
STAGES = ["startup","initial-transfer","queued-transfer","drain","blocked"]
LENGTH = [4,4,4,4,28]*len(ROWS)
NAMES = [f"{r}/{s}" for r in ROWS for s in STAGES]


def inputs(k, t):
    row, stage = divmod(k,5)
    phase = PHASE[stage]
    paused = row not in (5,8)
    frozen = paused and phase <= t < phase+7
    flush = row in (5,6) and phase <= t < phase+7
    u = t-min(7,max(0,t-phase)) if paused else t
    redirect = (row == 1 and t >= phase+3) or (row == 8 and t >= phase)
    return phase, frozen, flush, u, redirect


def transfers(n, phase, redirect):
    if n == 28:
        events = schedule(6)
    else:
        events = [(27,69,"P"),(27,111,"P"),(31,153,"P"),(31,195,"F")]
    if not redirect:
        return events
    # Only admitted words survive a START redirect. Discard partial transfer
    # credit from the superseded list. Fresh startup if the queue is empty.
    old = [(a,r,op) for a,r,op in events if a <= phase]
    fetch = phase + (2 if old else 25)
    service = old[-1][1] if old else fetch
    return old+[(fetch,service+42,"F")]


def progress(u, events, phase, redirect):
    if redirect:
        delta = u-phase
        if len(events) == 1 and delta < 23:
            return delta
        return int(u == events[-1][0]-1)
    if u < 23:
        return u
    for a,_,_ in events:
        if u < a:
            return max(0,u-a+4)
    return 0


def counters(k, t, phase, startup, active, full):
    row = k//5
    # A cleared counter does not cancel the operation being counted.
    # A startup that completes after the clear starts a fresh CMD counter.
    cleared = t >= phase + (3 if row == 7 else 7)
    cmd_clear = row in (2,4,7) and cleared and phase >= 23
    pipe_clear = row in (3,4,7) and cleared
    return (int(active and not full and not startup and not cmd_clear),
            int(active and not full and not pipe_clear))


def expected(k, t):
    phase, frozen, flush, u, redirect = inputs(k,t)
    n = LENGTH[k]
    events = transfers(n,phase,redirect)
    active = u < events[-1][1]
    startup = u-phase < 23 if redirect and len(events) == 1 else u < 23
    queue = [(r,op) for a,r,op in events if a <= u < r]
    retired = [op for _,r,op in events if r <= u]
    age = 42-(queue[0][0]-u) if queue else 0
    bits = sum((op == "F") << i for i,(_,op) in enumerate(queue))
    full = retired.count("F")
    end = BASE+8*n
    start = end-8 if redirect else BASE
    current = (end if u >= events[-1][0] else start) if redirect else (
        BASE+8*sum(a <= u for a,_,_ in events))
    dma = current < end
    # Frozen END latches addresses but does not trigger fresh DMA.
    if frozen and redirect and phase == 40:
        dma = False
    status = ((frozen << 1) | (flush << 2) | ((not full) << 3) | (active << 5)
              | ((active and not startup) << 6) | ((not active) << 7) | (dma << 8))
    buf,pipe = counters(k,t,phase,startup,active,full)
    values = (start,end,current,status,(0xFFFFF0+t)&0xFFFFFF,buf,pipe,0,8 | (32 if full else 0),
              full,retired.count("P"),full,len(retired),len(queue),age,bits,0,0,
              progress(u,events,phase,redirect),1,0)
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
            row = dict(case=NAMES[k], samples=0, bad_ticks=0, mmio_ticks=0, mismatches=Counter(), first={})
            results.append(row)
        actual = dict(zip(FIELDS,map(int,words[3:]),strict=True))
        want = expected(k,t)
        row["samples"] += 1
        row["mmio_ticks"] += int(any(actual[f] != want[f] for f in FIELDS[:9]))
        if want != actual:
            row["bad_ticks"] += 1
        for key in FIELDS:
            if actual[key] != want[key]:
                row["mismatches"][key] += 1
                row["first"].setdefault(key, [t,want[key],actual[key]])
    return results


def score(path):
    raw = path.read_bytes()
    witness = (HERE/"dp_device_boundaries/src/main.rt").read_bytes()
    return dict(witness_sha256=sha256(witness).hexdigest(), trace_sha256=sha256(raw).hexdigest(),
                cases=evaluate(raw.decode("ascii").splitlines()))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    print(json.dumps(score(parser.parse_args().trace), indent=2))
