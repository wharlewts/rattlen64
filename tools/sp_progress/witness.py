"""Check the two sampled poll loops against the private, immediate-schedule trace."""
from pathlib import Path
import sys

from tools.sp_progress.run import BUDGETS, CASES, require


def samples(path):
    steps, starts, polls = {}, [], 0
    with path.open("rb") as stream:
        for line in stream:
            if line.startswith(b"POLL "):
                t, polls, _, _, pad, success = map(int, line.split()[1:])
                if polls in (2, 32, 128, 1024):
                    require(success and not pad, "no neutral P1 response")
                    starts.append(t)
            elif line.startswith(b"USE "):
                t, *row = map(int, line.split()[1:])
                require(len(row) == 8 and t not in steps, "bad CPU sample")
                steps[t] = row
    require(len(starts) == 4 and len(steps) == 80000, "missing poll windows")
    for start in starts:
        yield {t: steps[t] for t in range(start + 1, start + 20001)}


def nightmare(window):
    edges = [t for t, row in window.items() if row[0] == 0x8007F53C]
    for t in edges:
        for delta, pc, addr in ((34, 0x80071D90, 0x9FF40), (12, 0x8007BE14, 0xA26E8)):
            row = window[t-delta]
            require((row[0], row[2], row[5]) == (pc, addr, 0), "callback gate changed")
        require(window[t+1][-1] == 0x8007F524, "different loop destination")
    return len(edges)


def gt(window):
    edges = [t for t, row in window.items() if row[0] == 0x80008498]
    for t in edges:
        row = window[t-22]
        require((row[0], row[2], row[5]) == (0x80048738, 0xF1338, 0), "queue count changed")
        require(window[t][3:5] == [0xFFFFFFFF, 0xFFFFFFFF] and window[t+1][-1] == 0x80008458,
                "different queue return or destination")
    return len(edges)


def check(folder):
    for slug, test, counts in zip(CASES[:2], (nightmare, gt), ([7, 25, 25, 25], [17]*4), strict=True):
        observations = [test(w) for w in samples(folder / f"{slug}.{BUDGETS[1]}")]
        require(observations == counts, "changed loop counts")
        print(slug, observations)


if __name__ == "__main__":
    check(Path(sys.argv[1]))
