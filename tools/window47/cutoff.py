"""Observe where signed cancellation switches from U/I to exact zero."""
import argparse
import csv
from pathlib import Path
import sys

from tiny import reduce_runs

IMAGES = {
    'cutadds': '362255f93bea0522b47fa3b47774cb6dfbec3ff1a432d687fb4c1ae888208b8b',
    'cutsubs': 'd6537e71864ae430ba4de72306274d0f49ec717ffed4c01ba2dbeacdd8b3921a',
    'cutaddd': 'dd5f00d82a458c6b67d4b6a410b7fde656ceb3d5b074fafd203ff9b193576fc0',
    'cutsubd': '1640b91f1fca416e0bdd96a0a21f0dcca8ef5a76b1742f2d0ca01cdb63c866ea',
}


def arguments(image, i):
    single = image.endswith('s')
    p, offset, sign = (23, 22, 31) if single else (52, 55, 63)
    e = offset + i//4
    rm = i % 4
    a = ((e + 1) << p) - 1
    b = a | (1 << sign) if image.startswith('cutadd') else a
    return f'{image[3:]}_e{e}_r{rm}', a, b, 0x01000000+rm


def report(path):
    with path.open() as f:
        rows = list(csv.DictReader(f))
    expected = {(name, *arguments(name, i)) for name in IMAGES for i in range(36)}
    found = {(r['image'], r['packet'], *(int(r[k], 16) for k in ('a', 'b', 'initial'))) for r in rows}
    if expected != found or len(rows) != len(expected):
        raise ValueError('incomplete, duplicate or altered cancellation grid')
    for image in IMAGES:
        for i in range(9):
            group = [r for r in rows if r['image'] == image and
                     r['packet'].split('_')[1] == arguments(image, i*4)[0].split('_')[1]]
            changed = []
            for r in sorted(group, key=lambda row: row['initial']):
                def pair(prefix):
                    return r[prefix+'_bits'], r[prefix+'_fcsr']
                if pair('new-default') != pair('new-pipeline'):
                    raise ValueError('mode divergence')
                changed.extend(pair('new-default') != pair(n) for n in ('1', '2', '3'))
            yield image, group[0]['packet'].split('_')[1], sum(changed), len(changed)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    parser.add_argument('--score', action='store_true')
    args = parser.parse_args()
    rows = (report(args.path) if args.score
            else reduce_runs(args.path, images=IMAGES, inputs=arguments))
    csv.writer(sys.stdout, lineterminator='\n').writerows(rows)
