"""Bounded observation shifts on archived warm AI transactions."""
from argparse import ArgumentParser
from collections import Counter
from functools import lru_cache
from pathlib import Path
import json

import aicarry as carry
from aicarry import HERE, TOOL, ZERO, PAUSED, ai, compact, digest, read, require

PLAN = "5932e9d03b79c8060b7cb84258eca1070bf3ac73226e94682c41a72725361542"
ARCHIVE = HERE/"aipoll-results.json"
DELTAS = range(-16,17)
PERIOD = 2927


def profiles():
    return {lane+"-"+key:ai.profile(key) for lane in carry.LANES
            for key in ai.jobs() if key.startswith("obs-")}


def reduce(matrix, old):
    require(ai.reduce_all(matrix,old) == read(TOOL/"ai-window.json"), "original archive")
    result = {}
    for name,g in profiles().items():
        lane,key = name.split("-",1)
        steps = read(TOOL/"ai-window.json")["lanes"][lane]["jobs"][key]["steps"]
        records, checked = ai.parse((old/name/"trace").read_text(),g,steps)
        vec = []
        for (c,pc),anchor in sorted(checked.items()):
            if pc == 0x7bc:
                continue
            event = carry.sample(records,checked,g,c)
            require(anchor[5:7] == [1,1519] and anchor[15] in (0,4), "anchor state")
            s,length,m = event[-3:]
            live = timeline((*anchor[7:12],anchor[15]),PERIOD-anchor[12],m)
            for sample, dt in zip(ai.SAMPLES[g][0 if g == ZERO else 2], (s,length,m)):
                row, = records[c,sample]
                require(live[dt] == ((0,0x40000000,0xc0000001)[row[7]],row[8],row[15]),
                        "clock replay drift")
            vec.append([c,*event[4:],anchor[15]])
        result[name] = vec
    return result


@lru_cache(maxsize=8192)
def timeline(state, tick, last):
    """Clock-by-clock sensitivity up to MI. No device writes in this interval."""
    slots, head, tail, ready, timer, pending = state
    out = [None]
    for t in range(1,last+1):
        if t == tick and ready >= 4:
            ready -= 4
        if slots and ready <= 8:
            timer -= 1
            if timer == 0:
                require(head >= 8 and head % 8 == 0, "bad head")
                ready += 8
                timer = 38
                head -= 8
                if head == 0:
                    if slots == 2:
                        pending = 4
                    head, tail, slots = tail, 0, int(tail != 0)
        out.append(((0,0x40000000,0xc0000001)[slots],head,pending))
    return tuple(out)


def packed(g, series, s, length, m):
    require(0 < s < length < m < len(series), "sample order")
    n = series[length][1]
    if g == ZERO:
        n = min(n,32)
    return series[s][0] | (n<<3) | series[m][2]


def sweep(g, row, expected):
    c,slots,head,tail,ready,timer,phase,s,length,m,pending = row
    require(0 <= phase < PERIOD and 0 < s < length < m < 100 and 0 < timer <= 38
            and ready in range(0,17,4) and slots in (0,1,2) and pending in (0,4), "state")
    state = (slots,head,tail,ready,timer,pending)
    live = timeline(state,PERIOD-phase,m)
    observed = {delta:packed(g,live,s,length+delta,m)
                for delta in DELTAS if s < length+delta < m}
    require(observed[0] == expected, "per-clock baseline")
    # At most one DAC edge before MI. Group phases whose first edge falls after MI.
    phases = Counter(packed(g,timeline(state,tick,m),s,length,m) for tick in range(1,m+1))
    phases[packed(g,timeline(state,0,m),s,length,m)] += PERIOD-m
    require(sum(phases.values()) == PERIOD, "phase coverage")
    return observed, phases


def replay_job(g, vec, guest, misses, silent):
    trials = list(range(2251,2281) if g == ZERO else range(2401,2419))
    index = 1 if g == ZERO else 3
    require([x[0] for x in vec] == trials, "missing window")
    base = {c:guest[c,index] for c in trials}
    obs, sensitivity = {}, {}
    for row in vec:
        c = row[0]
        obs[c],phases = sweep(g,row,base[c])
        sensitivity[c] = PERIOD - phases[base[c]]
    common = set.intersection(*(set(x) for x in obs.values()))
    changes = {d:{c:value[d] for c,value in obs.items() if value[d] != base[c]} for d in common}
    isolated = {c:[d for d,v in obs[c].items() if v == base[c]+64] for c in carry.TARGETS[g]}
    holdouts = {c:[d for d,v in obs[c].items() if v != base[c]]
                for c in trials if c not in carry.TARGETS[g]}
    matched = {}
    for n,miss in enumerate(misses):
        if n%2 != silent:
            continue
        require(all(i == index and c in isolated and v == base[c]+64 for c,i,v in miss),
                "unexpected physical miss")
        matched[n+1] = sorted(d for d in common if changes[d] == {c:v for c,i,v in miss})
    return dict(isolated=isolated, capture=matched, phase_changes=sensitivity,
                held_changes={c:v for c,v in holdouts.items() if v})


def score(rows):
    require(digest((HERE/"aipoll-plan.md").read_bytes()) == PLAN, "predictions")
    d = read(carry.RECEIPT)
    previous = carry.score(d)
    require(set(rows) == set(profiles()), "job grid")
    output = {}
    for name,g in profiles().items():
        guest = {(c,i):v for c,i,v in d["cases"][g]}
        repeat = ai.visits(g,guest)["repeat"]["misses"]
        vec = rows[name]
        old = {x[0]:x[4:-1] for x in d["original"][name]}
        require(all(r[1:-1] == old[r[0]] for r in vec if r[0] in old), "anchor drift")
        output[name] = replay_job(g, vec, guest, repeat, "-silent-" in name)
    return dict(unresolved=previous["unresolved"], jobs=output)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--reduce", nargs=2, type=Path, metavar=("MATRIX","ORIGINAL"))
    args = parser.parse_args()
    rows = read(ARCHIVE)
    if args.reduce:
        require(reduce(*args.reduce) == rows, "archive drift")
    print(compact(score(rows)))


if __name__ == "__main__":
    main()
