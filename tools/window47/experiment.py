"""Validate the isolated 5b49570 multiplication experiment separately."""
import argparse
import csv
from pathlib import Path
import sys

import boundary
import tiny

RUNNER = '3a136eca6443ca968a52b04a925d8bbb51cf293fd230269b8c3efd63f6735732'
INTEGRATED = 'e767d33050a6ade25cbe253d57ce43430d15951353c74686f76c3e98f0078b51'
MODES = ('experiment-default', 'experiment-pipeline', '1', '2', '3')


def reduce_runs(root, edge, integrated=False):
    inputs = boundary.arguments if edge else None
    images = ({k: v for k, v in boundary.IMAGES.items() if k.startswith('edge')}
              if edge else tiny.IMAGES)
    if integrated:
        modes = ('fixed-default', 'fixed-pipeline', '1', '2', '3')
        return tiny.reduce_runs(root, modes, images=images, inputs=inputs,
                                runner=INTEGRATED, prefix='fixed-')
    return tiny.reduce_runs(root, MODES, images=images, inputs=inputs, runner=RUNNER, prefix='experiment-')


def compare(before, after, integrated=False):
    trial_prefix = 'fixed-' if integrated else 'experiment-'
    with before.open() as f:
        baseline = {(r['image'], r['packet']): r for r in csv.DictReader(f)}
    with after.open() as f:
        trials = list(csv.DictReader(f))
    expected = {k for k in baseline if not k[0].startswith('cancel')}
    if len(trials) != len(expected) or {(r['image'], r['packet']) for r in trials} != expected:
        raise ValueError('packet inventory changed')
    for im in sorted({r['image'] for r in trials}):
        for mode in ('default', 'pipeline'):
            hits = [0, 0]
            for row in trials:
                if row['image'] != im:
                    continue
                old = baseline[im, row['packet']]
                if any(v != old[k] for k, v in row.items() if not k.startswith(trial_prefix)):
                    raise ValueError('input or console record changed')
                for k in ('bits', 'fcsr'):
                    if 'mul' not in im and old['new-'+mode+'_'+k] != row[trial_prefix+mode+'_'+k]:
                        raise ValueError('non-MUL change')
                for n in ('1', '2', '3'):
                    for i, (r, prefix) in enumerate(((old, 'new-'), (row, trial_prefix))):
                        hits[i] += all(r[prefix+mode+'_'+f] == row[n+'_'+f] for f in ('bits', 'fcsr'))
            yield im, mode, *hits


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    parser.add_argument('--edge', action='store_true')
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--integrated', action='store_true')
    args = parser.parse_args()
    rows = (compare(args.baseline, args.path, args.integrated) if args.baseline
            else reduce_runs(args.path, args.edge, args.integrated))
    csv.writer(sys.stdout, lineterminator='\n').writerows(rows)
