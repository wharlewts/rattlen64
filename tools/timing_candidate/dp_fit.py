"""Exhaustive timing comparison on the two development lists in next_terminal."""
from argparse import ArgumentParser
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from log_review import HERE, HASH, ledger, require

ARCHIVE = HERE/"dp-samples.json"
CLOCKS = (0x82c, 0x834, 0x838, 0x83c, 0x86c, 0x870, 0x874, 0x89c, 0x8a0,
          0x8a4, 0x8cc, 0x8d0, 0x8d4, 0x900, 0x904, 0x908)
READS = [0x120, 0x160, 10, 0, 0x160, 30, 0, 0x60, 70, 0, 0x60, 70, 0, 0, 70, 32]
ORDER = ("overlap", "wait")
IMAGES = ("obs-terminal-next_terminal-pipeline", "obs-terminal-next_terminal-silent-pipeline")


def windows(path):
    groups = []
    for line in path.read_bytes().splitlines():
        marker, *data = line.split()
        require(marker == b"RD" and len(data) == 14, "unknown snapshot")
        values = list(map(int, data))
        pc = values[1]-0x80000000
        if pc == 0x828:
            if len(groups) == 2:
                break
            require(values[7] == 0x2e0230, "wrong list length")
            groups.append([])
            base = values[5]
        if groups and pc in CLOCKS:
            require(pc == CLOCKS[len(groups[-1])], "unexpected PC")
            groups[-1].append((values[5]-base) & 0xffffff)
    require(len(groups) == 2, "missing FLUSH arm")
    return groups


def build(folder, binaries):
    traces, hashes = {}, {}
    for order in ORDER:
        hashes[order] = sha256((binaries/f"rdclock-{order}-warm").read_bytes()).hexdigest()
        for job in IMAGES:
            name = f"{order}-{job}"
            traces[name] = windows(folder/name)
    return dict(ledger=HASH, traces=traces, runners=hashes)


def timeline(group, capacity, start, service, length=70):
    """Earliest arrivals subject to available slots and serial service."""
    arrivals, retirements = [], []
    clock = start
    while len(arrivals) < length:
        batch = min(group, length-len(arrivals))
        occupied = len(arrivals)+batch-capacity
        if occupied > 0:
            clock = max(clock, retirements[occupied-1])
        clock += 2*batch
        for _ in range(batch):
            arrivals.append(clock)
            retirements.append(max(clock, retirements[-1] if retirements else 0)+service)
    return arrivals, retirements


def project(times, start, arrivals, retirements):
    """STATUS without FLUSH (common mask), then independent CURRENT and MI samples."""
    end = retirements[-1]
    def status(t):
        return (0x100 if t < arrivals[-1] else 0) | (0x20 if t < end else 0) | (
            0x40 if start <= t < end else 0)
    words = [status(times[0])]
    for s, c, i in zip(times[1::3], times[2::3], times[3::3], strict=True):
        words.extend((status(s), bisect_right(arrivals, c), 32 if i >= end else 0))
    return words


def observations(doc):
    jobs = ledger()
    require(doc["ledger"] == HASH and set(doc["runners"]) == set(ORDER) and
            len(set(doc["runners"].values())) == 2 and
            set(doc["traces"]) == {f"{m}-{k}" for m,k in product(ORDER,IMAGES)}, "scope")
    rows = Counter()
    for order, job in product(ORDER, IMAGES):
        groups = doc["traces"][f"{order}-{job}"]
        require(job in jobs and len(groups) == 2, "wrong calibration set")
        for row in groups:
            require(len(row) == len(CLOCKS) and all(type(t) is int and 0 < t < 5000 for t in row)
                    and row == sorted(set(row)), "invalid clock")
            rows[tuple(row)] += 1
    return rows


def fit(doc):
    rows = observations(doc)
    histogram, best = Counter(), []
    minimum = len(READS)*sum(rows.values())+1
    for params in product((1,2,4), range(16,33), range(16,33), range(32,65)):
        arrivals, retirements = timeline(*params)
        errors = sum(n*sum(x != y for x,y in zip(project(t, params[2], arrivals, retirements),
                                                  READS, strict=True)) for t,n in rows.items())
        histogram[errors] += 1
        if errors < minimum:
            best, minimum = [], errors
        if errors == minimum:
            best.append(params)
    best.sort(key=lambda r: (r[0],r[1],abs(r[2]-20),r[3],r[2]))
    return dict(histogram=dict(sorted(histogram.items())), minimum=minimum, tied=best, chosen=best[0])


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--build", nargs=2, type=Path)
    args = cli.parse_args()
    panel = build(*args.build) if args.build else json.loads(ARCHIVE.read_bytes())
    observations(panel)
    print(json.dumps(panel if args.build else fit(panel), indent=2))
