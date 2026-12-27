"""Report every control and model on the counterbalanced warm SP packets."""
import argparse
from collections import Counter
import csv
from pathlib import Path
from statistics import mean

from rotation import IMAGES, PACKETS, RUNNERS, packet


def load(path):
    with path.open() as f:
        rows = list(csv.DictReader(f))
    keys = {(r['profile'], int(r['slot'])) for r in rows}
    if len(rows) != len(keys) or keys != {(p, i) for p in IMAGES for i in range(12)}:
        raise ValueError('incomplete or repeated trial')
    for r in rows:
        if packet(r['profile'], int(r['slot'])) != r['transfer']:
            raise ValueError('incorrect packet order')
    return rows


def pair(row, mode):
    p, c = int(row[mode+'_polls']), int(row[mode+'_count'])
    if p <= 0 or c < 0:
        raise ValueError('invalid poll or Count')
    return p, c


def metrics(rows, mode):
    errors = []
    observed = []
    ceiling = 0
    for row in rows:
        polls, count = pair(row, mode)
        samples = [pair(row, str(n)) for n in (1, 2, 3)]
        ceiling += max(Counter(samples).values())
        errors.extend((abs(p-polls), abs(c-count)) for p, c in samples)
        observed.extend(samples)
    return (len(errors), sum(p == 0 for p, c in errors), sum(c == 0 for p, c in errors),
            errors.count((0, 0)), f'{mean(c for p, c in errors):.3f}', ceiling,
            f'{mean(p for p, c in observed):.3f}', f'{mean(c for p, c in observed):.3f}')


def groups(rows):
    yield 'all', rows
    yield 'first', [r for r in rows if r['slot'] == '0']
    later = [r for r in rows if r['slot'] != '0']
    yield 'later', later
    for key in ('x', 's'):
        bank = [r for r in later if r['profile'][3] == key]
        yield key, bank
        for op in PACKETS:
            yield key+'_'+op, [r for r in bank if r['transfer'] == op]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    print('group mode N polls Count joint MAE modal_ceiling hw_mean_polls hw_mean_Count')
    for name, rows in groups(load(parser.parse_args().csv)):
        for mode in RUNNERS:
            print(name, mode, *metrics(rows, mode))
