"""Recalculate warm DMA timing residuals from the public Window 54 CSV."""
import argparse
from collections import Counter
import csv
from pathlib import Path

from holdout import IMAGES, RUNNERS


def score(path):
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    expected = {(name, i) for name in IMAGES for i in range(3200, 3212)}
    if len(rows) != len(expected) or {(r['profile'], int(r['id'])) for r in rows} != expected:
        raise ValueError('incomplete or duplicated packet')
    modes = ['default', 'pipeline', *RUNNERS]
    for name in [*IMAGES, 'all']:
        stats = {m: Counter() for m in modes}
        ceiling = 0
        for row in rows:
            if name != 'all' and name != row['profile']:
                continue

            def pair(m):
                p, c = int(row[m+'_polls']), int(row[m+'_count'])
                if p < 1 or c < 0:
                    raise ValueError('invalid timer data')
                return p, c

            if pair('pipeline') != pair('fifo-off'):
                raise ValueError('disabled model differs from baseline')
            observed = [pair(str(n)) for n in range(1, 4)]
            ceiling += max(Counter(observed).values())
            for mode, counts in stats.items():
                polls, count = pair(mode)
                for p, c in observed:
                    counts.update(n=1, polls=polls == p, count=count == c,
                                  joint=(polls, count) == (p, c), error=abs(count-c))
        for mode, s in stats.items():
            yield (name, mode, s['n'], s['polls'], s['count'], s['joint'],
                   f"{s['error']/s['n']:.3f}", ceiling)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    print('image mode trials polls Count joint MAE modal_ceiling')
    for result in score(parser.parse_args().csv):
        print(*result)
