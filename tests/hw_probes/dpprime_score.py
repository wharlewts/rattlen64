"""Recover terminal command progress from actual DP clocks and linked I-cache windows."""
from argparse import ArgumentParser
from bisect import bisect_right
from collections import Counter
from itertools import islice
from pathlib import Path
import json
import sys

from dpprime import PLAN, KEYS, HERE, dpedge, digest, read, require
sys.path.insert(0, str(HERE.parents[1]/"tools/timing_candidate"))
import dp_fit

ARCHIVE = HERE/"dpprime.json"
PCS = (*range(0x824, 0x860, 4), *((0x860, 0x864, 0x868)*64),
       *range(0x86c, 0x890, 4), *((0x890, 0x894, 0x898)*960), 0x89c, 0x8a0, 0x8a4)
READS = dp_fit.CLOCKS[:10]
GPR = (10, 11, 12, 13, 11, 12, 13, 11, 12, 13)
BASE = 0x2e0000


def reduce_trial(stream, words, trial, service):
    costs, fills, ticks = [], [], []
    length = 76 if trial < 2 else 84
    arr, ret = dp_fit.timeline(2, 26, 23, service, length)
    for i, (pc, line) in enumerate(zip(PCS, stream, strict=True)):
        marker, *tail = line.split()
        require(marker == b"DE" and len(tail) == 22, "malformed trace")
        r = tuple(map(int, tail))
        require(r[1] == 0x80000000+pc and r[-1] == 4-trial, "unexpected instruction")
        if i:
            require(r[0] == prev[0]+1 and r[2] == prev[3] and r[4] == prev[5], "lost clocks")
        prev = r
        if pc == 0x828:
            t0 = r[16]
            start = r[5]-t0
        if i:
            t = (r[5]-start) & 0xffffff
            fetched, retired = bisect_right(arr, t), bisect_right(ret, t)
            require(r[6] == BASE+fetched*8 and r[7] == BASE+length*8 and
                    r[14] == fetched-retired and r[9] == (32 if retired == length else 0),
                    f"DP timeline mismatch at {pc:#x} tick {t}")
            age = (t-arr[0]) % service if fetched > retired else 0
            require(age == r[15], f"service age {pc:x}, t={t} expected={age} got={r[15]} trial={trial}")
        require(r[17] in (0, 1) and r[19] == 1 and r[18] == r[20], "I-cache state")
        if not r[17]:
            fills.append(pc)
        if pc in READS:
            j = len(ticks)
            value = r[GPR[j]]
            mask = (0x777, 0xffffffff, 32)[(j-1)%3] if j else 0x777
            require(pc == READS[j] and value & mask == words[j+1], "guest readback")
            ticks.append(t)
        if r[3]-r[2] != 1:
            costs.append([pc, r[3]-r[2]])
    return dict(origin=t0, ticks=ticks, costs=costs, fills=fills)


def build(directory, receipt):
    doc = read(receipt)
    doc["observer"] = digest((HERE/"dpedge-trace.patch").read_bytes())
    for row in doc["runs"]:
        key = row["key"]
        raw = (directory/"-".join(map(str, key))).read_bytes()
        require(digest(raw) == row["trace"], "trace changed")
        lines = iter(raw.splitlines())
        row["trials"] = [reduce_trial(islice(lines, len(PCS)), row["words"][1+31*j:], j, key[0])
                         for j in range(4)]
        require(next(lines, None) is None, "additional trial")
    return doc


def check(trial, words, service, j):
    n = 76 if j < 2 else 84
    arrivals, retired = dp_fit.timeline(2, 26, 23, service, n)
    times = trial["ticks"]
    require(len(times) == len(READS) and all(type(t) is int for t in times)
            and times == sorted(set(times)) and trial["origin"] in (0, 1), "wrong samples")
    guest = list(words[1:11])
    for k in (0, 1, 4, 7):
        guest[k] &= ~4
    for k in (2, 5, 8):
        guest[k] = (guest[k]-BASE)//8
    require(dp_fit.project(times, 23, arrivals, retired) == guest, "recurrence disagrees with guest")
    costs = dict(trial["costs"])
    fills = trial["fills"]
    require(len(costs) == len(trial["costs"]) and set(costs) == set(READS) | set(fills)
            and all(2 <= c <= 70 for c in costs.values()), "bad instruction duration")
    require(fills in ([], [0x840, 0x860, 0x880, 0x8a0]), "bad line list")
    for pc in fills:
        require(costs[pc] == 47 if pc != 0x8a0 else costs[pc] in (68, 69), "wrong miss cost")
    # Every boundary is within one tick of the 2:3 conversion, excluding
    # the RCP tick already serviced by the END instruction.
    elapsed = 0
    for pc in PCS[2:]:
        elapsed += costs.pop(pc, 1)
        if pc in READS:
            rcp = times[READS.index(pc)]-trial["origin"]
            require(abs(3*rcp-2*elapsed) <= 2, "inconsistent CPU and RCP clocks")
        if pc == 0x8a0:
            sample = elapsed
    return sample, times[8], guest[8], guest[9]


def score(doc):
    parent = read(dpedge.ARCHIVE)
    require(doc["protocol"] == PLAN == digest((HERE/"dpprime-plan.md").read_bytes())
            and doc["observer"] == digest((HERE/"dpedge-trace.patch").read_bytes()), "wrong protocol")
    require(doc["runners"][:4] == parent["runners"] and
            len(set(doc["runners"])) == len(doc["runners"]) == 8, "wrong runners")
    require(len(set(doc["images"].values())) == len(doc["images"]) == 6 and
            [doc["images"][f"original-{s}"] for s in (False, True)] == parent["images"][:2],
            "wrong image set")
    old = {tuple(r["key"]): r["stdout"] for r in parent["runs"]}
    hits, errors, drift, matched, seen = {}, [], [], {}, {}
    for key, r in zip(KEYS, doc["runs"], strict=True):
        service, lane, arm, silent, i = key
        require(r["key"] == list(key) and len(r["trials"]) == 4 and
                all(0 < r[k] <= 50_000_000 for k in ("primer", "steps")),
                "invalid job")
        if arm == "original":
            require(old[service, lane, 76, silent, i] == r["stdout"], "unmatched original")
        pair = service, lane, arm, i
        if seen.setdefault(pair, r["words"]) != r["words"]:
            drift.append(key)
        dpedge.windows(76, r["words"])
        for j, trial in enumerate(r["trials"]):
            cpu, ticks, count, irq = check(trial, r["words"][1+31*j:], service, j)
            if j >= 2:
                continue
            expect = 4 if j == 0 and arm != "prefill" else 0
            predicted = 76 if service == 42 else (74 if expect else 70)
            if len(trial["fills"]) != expect or count != predicted or irq:
                errors.append([*key, j])
            hits.setdefault(f"{arm}/{service}/{j}", set()).add((ticks, count))
            if j == 0:
                matched.setdefault((service, lane, silent, i), {})[arm] = (cpu, ticks)
    deltas = Counter((v["control"][0]-v["prefill"][0], v["control"][1]-v["prefill"][1])
                     for v in matched.values())
    return dict(errors=errors, drift=drift, gaps=[[a,b,count] for (a,b),count in sorted(deltas.items())],
                samples={k: sorted(v) for k,v in hits.items()})


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--build", type=Path, nargs=2)
    args = cli.parse_args()
    doc = build(*args.build) if args.build else read(ARCHIVE)
    result = score(doc)
    print(json.dumps(doc if args.build else result, separators=(",", ":")))
