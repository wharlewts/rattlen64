"""Separate cancellation and full-precision product boundary checks."""
import argparse
import csv
from math import isqrt
from pathlib import Path
import sys

from tiny import reduce_runs

IMAGES = {
    'canceladds': '10076ee20a049e895ff677ae390d9a1969a783fbc272b7b62bbfef4187a5dd16',
    'cancelsubs': '1e858c814f09558fe2540e8d92caa5c93e7f6c66680deed099564d05b95a9239',
    'canceladdd': '69fc8820eda12453f7ebd7c24487a40053a9b7eed983048bd0bd041be189907e',
    'cancelsubd': '4227b44610d23ea761a9a373d43869ac4d63d635b7cba0b00b9076cca68c59ad',
    'edgemuls': 'ab7b99761a355e1f4ef5fe46947e18cd0dd6a882df01ec85f7314d5818e46d14',
    'edgemuld': '65da320eeb33b5f9b5213ae1ac6c1e433aa9d23b7f43441cf078a3df14f99266',
}


def arguments(image, i):
    single = image.endswith('s')
    p, bias = (23, 127) if single else (52, 1023)
    m = 1 << p
    sign = 1 << (31 if single else 63)
    op = image[-4:]
    if image.startswith('cancel'):
        exponents = [1, 2, 3, 4, 5, 7, 8, 9, 12, 15, 16, 17, 20, 21, 22, 23, 24, 25,
                     26, 27, 28, 31, 32, 33, 48, 50, 51, 52, 53, 54, 55, 56, 63, 64, bias, 2*bias]
        e = exponents[i]
        a = e*m + (m//3 if i%2 else 0)
        b = a | sign if op.startswith('add') else a
        return f'{op}_e{e}', a, b, 0x01000000
    near, far = isqrt(m//4), isqrt(m//2)
    t = [2, near-1, near, near+1, far-1, far, far+1, far+2, 2*far][i//4]
    flip = i//2 % 2
    rm = (2+flip) if i%2 else 0
    return f'{op}_t{t}_{flip}_{rm}', (m+t) ^ (sign*flip), bias*m-2*t, 0x01000000+rm


def prediction(row):
    # Inputs are (m+t)/m and (m-t)/m scaled by the minimum normal.
    # The deficit from the boundary is exactly t^2/m subnormal units.
    image = row['image']
    if not image.startswith('edge'):
        raise ValueError('product test only')
    p = 23 if image.endswith('s') else 52
    sign = 1 << (31 if p == 23 else 63)
    m = 1 << p
    a = int(row['a'], 16)
    t = (a % sign) - m
    initial = int(row['initial'], 16)
    nearest = initial % 4 == 0
    carried = 4*t*t <= m if nearest else 2*t*t < m
    value = (a & sign) | (m if carried or not nearest else 0)
    return value, initial | (0x1004 if carried else 0x300c)


def score(path):
    with path.open() as f:
        rows = list(csv.DictReader(f))
    expected = {(name, *arguments(name, i)) for name in IMAGES for i in range(36)}
    found = {(r['image'], r['packet'], *(int(r[k], 16) for k in ('a', 'b', 'initial'))) for r in rows}
    if expected != found or len(rows) != len(expected):
        raise ValueError('incomplete, duplicate or altered grid')
    for name in IMAGES:
        cases = [r for r in rows if r['image'] == name]
        for mode in ('new-default', 'new-pipeline', 'prediction'):
            if mode == 'prediction' and name.startswith('cancel'):
                continue
            misses = []
            for r in cases:
                def pair(m):
                    return int(r[m+'_bits'], 16), int(r[m+'_fcsr'], 16)
                value = prediction(r) if mode == 'prediction' else pair(mode)
                misses.extend(r['packet'] for n in ('1', '2', '3') if pair(n) != value)
            yield name, mode, 108-len(misses), 108, ' '.join(sorted(set(misses)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    parser.add_argument('--score', action='store_true')
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator='\n')
    if args.score:
        writer.writerows(score(args.path))
    else:
        writer.writerows(reduce_runs(args.path, images=IMAGES, inputs=arguments))
