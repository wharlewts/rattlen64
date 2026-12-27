"""Summarize per-trial comparisons without pooling reset classes or cases."""
import argparse
import csv
from collections import Counter
from pathlib import Path
from statistics import median

from polling import IMAGES


def metrics(path):
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    keys = {(r['profile'], int(r['id'])) for r in rows}
    if len(keys) != len(rows) or keys != {(p, i) for p in IMAGES for i in range(3200,3212)}:
        raise ValueError('incomplete or duplicated cases')
    for profile in IMAGES:
        polls, counts = [], []
        matches = Counter()
        best = 0
        for r in rows:
            if r['profile'] != profile:
                continue
            def pair(prefix):
                return int(r[prefix+'_polls']), int(r[prefix+'_count'])
            trials = [pair(str(n)) for n in (1,2,3)]
            # Even a separately fitted constant pair for EACH packet cannot
            # cover more than its modal multiplicity in these observations.
            best += max(Counter(trials).values())
            for observed in trials:
                polls.append(observed[0])
                counts.append(observed[1])
                for mode in ('default','pipeline'):
                    predicted = pair(mode)
                    matches[mode+'_polls'] += observed[0] == predicted[0]
                    matches[mode+'_count'] += observed[1] == predicted[1]
                    matches[mode+'_both'] += observed == predicted
        yield profile, len(polls), sorted(Counter(polls).items()), median(counts), best, matches


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    for profile, n, hist, ticks, best, matches in metrics(parser.parse_args().csv):
        print(profile, n, hist, ticks, best, dict(matches))
