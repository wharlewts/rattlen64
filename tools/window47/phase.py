"""Compare a fixed active/idle packet after different amounts of untimed work."""
import argparse
import csv
from pathlib import Path
import sys

from polling import records
from rotation import RUNNERS, packet

IMAGES = {
    'phsa00': 'a1fc1bf782ebed043fced5c11d365eae5a2a52d329d7e2cf078872cad55d284f',
    'phsc00': '30c04e5a5c24b3a0aa8e1806db591adbda7e0b8569098d1adac3e1d7b66600cf',
    'phsa01': '8baf8c073e2769ab3cd7e4190dde4a8ff939b926e55e30de8b2b8fb467261349',
    'phsc01': 'cf7fdd35b6e851930d79acc7d08bb614ddae40030bcced836e00a170734b98d6',
    'phsa02': 'afbe725c120de586728d974f9df92820ae93f09dca8b862d9bfc5cd292f381e6',
    'phsc02': '14b6830da40e009057b0f314e5dd99867b4137b2b090b17010d302c63be67fb9',
    'phsa03': '606fce8c4356616ea14b82dced2236a01688d1a6b8d93bb6d6f57d43b0afcb33',
    'phsc03': 'c617315cd2b1bed2b4cc05104562465b0c963f148c4d41b1d5b88ed472039f4a',
    'phsa10': '8ea15e9bfc9cc6fd7af83f6eaadbf80137ab510ae584f5e26ded5a6ea0e75a6d',
    'phsc10': 'bfe00cc309d8b0dd0c9e7f6145aece6b2628c7518eb034bf6b376dcddbbf1de0',
    'phsa23': '90e156e28ebebe25f6cd12ab4e29371a5669fddd5c681cd32680fe8ad502d2d4',
    'phsc23': 'c8b6a54e39994209f6bbb5699f30c7189a1abac25ce0c00332e932d65e67ff9e',
}
MODEL = 'phase-directional'


def label(profile, slot):
    if profile.startswith('phsc') and slot == 9:
        return 'idle_read'
    return packet('rowx06', slot)


def reduce_runs(root, modes=(MODEL, '1', '2', '3')):
    yield ['image', 'slot', 'packet', 'extra'] + [m+'_'+k for m in modes for k in ('polls', 'count')]
    seen = set()
    reference = {}
    for name in IMAGES:
        runs = [records(root, name, m, seen, images=IMAGES, engine='pipeline',
                        runner=RUNNERS['fifo-directional']) for m in modes]
        for j, group in enumerate(zip(*runs, strict=True)):
            slot, field = divmod(j, 9)
            op = label(name, slot)
            keys = ['name', 'expected', 'observed']
            if field != 2:
                keys.extend(['aux', 'detail'])
            expected = reference.setdefault((op, field), group[0])
            if any(r[k] != expected[k] for k in keys for r in group):
                raise ValueError(f'data mismatch at {name} {j}')
            if expected['name'].split('::')[0] != op:
                raise ValueError(f'wrong packet {name} {j}')
            if field == 2:
                yield [name, slot, op, 5*int(name[-2:])] + [r[k] for r in group for k in ('aux', 'detail')]


def score(path):
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    keys = {(r['image'], int(r['slot'])) for r in rows}
    if len(keys) != len(rows) or keys != {(n, i) for n in IMAGES for i in range(12)}:
        raise ValueError('incorrect phase grid')
    for r in rows:
        name, i = r['image'], int(r['slot'])
        if r['packet'] != label(name, i) or int(r['extra']) != 5*int(name[-2:]):
            raise ValueError('incorrect phase metadata')
    for start, end in ((0, 9), (9, 10), (10, 12)):
        for arm in ('a', 'c'):
            selected = [r for r in rows if start <= int(r['slot']) < end and r['image'][3] == arm]
            hits = [0, 0, 0]
            for r in selected:
                for n in ('1', '2', '3'):
                    poll, count = [int(r[n+'_'+k]) == int(r[MODEL+'_'+k]) for k in ('polls', 'count')]
                    hits[0] += poll
                    hits[1] += count
                    hits[2] += poll and count
            yield arm, start, end-1, len(selected)*3, *hits


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    parser.add_argument('--score', action='store_true')
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator='\n')
    if args.score:
        writer.writerow(['arm', 'first', 'last', 'n', 'polls', 'count', 'joint'])
        writer.writerows(score(args.path))
    else:
        writer.writerows(reduce_runs(args.path))
