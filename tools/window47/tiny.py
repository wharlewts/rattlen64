"""Compare normal-input underflow, cancellation and overflow probes."""
import argparse
import csv
from pathlib import Path
import sys

from division import FIXED
from polling import records

IMAGES = {
    'tinydivs': '1ee62895ff3f4cad6910f248bf0b55644d32c36f5d10bb7e1b06aa478d8464cd',
    'tinymuls': 'eefaaa8dbd2fb9d8473a7f4cce466c704ce76fc2d8c49a7282db36bc013b7a5c',
    'tinyadds': '3b8a6cb028569d4a092f33221d3bca540d2a2083ac3dada9584d989f8ea783a1',
    'tinysubs': 'd13251e481dc377368c1232714cee281448b261d8a20be660174076351c491d9',
    'tinydivd': '5b2dd470e621d576b8dfcabdad500a29c109eed2bc79124ea6140793fedc80bf',
    'tinymuld': '87aebf1b71b4e8d6c60e65915a34f3e780b456adb49b8d6773d279bd32e9cdd9',
    'tinyaddd': '8d965be29f16791f47ce6dbf67daec72906dbdb44f625035e331ace4ee6efb6a',
    'tinysubd': '8b3d8fa04932e9ee8231e74f09cfee9f560ae59ef74fbb40ee9b78a5c056f2be',
}
MODES = ('new-default', 'new-pipeline', '1', '2', '3')


def arguments(op, fmt, i):
    p, bias = (23, 127) if fmt == 's' else (52, 1023)
    sign = 1 << (31 if fmt == 's' else 63)
    m = 1 << p
    one = bias*m
    two, top = one+m, 2*one+m-1
    pairs = {
        'div': [(m, two), (m, one+1), (m+1, one+2), (top, one-m)],
        'mul': [(m, one-m), (m, one-1), (m+1, one-2), (top, two)],
        'add': [(m+1, sign|m), (2*m, sign|(m+1)), (m, sign|m), (top, top)],
        'sub': [(m+1, m), (2*m, m+1), (m, m), (top, top|sign)],
    }
    k, variant = divmod(i, 8)
    flip, rm = divmod(variant, 4)
    a, b = (pairs[op]+[(one, two)])[k]
    return (f'{op}{fmt}_{k}_{flip}_{rm}', a ^ (sign*flip),
            b ^ (sign*flip if op in ('add', 'sub') else 0), 0x01000000+rm)


def reduce_runs(root, modes=MODES, *, images=IMAGES, inputs=None, runner=FIXED, prefix="new-"):
    seen = set()
    yield ['image', 'packet', 'a', 'b', 'initial'] + [m+'_'+k for m in modes for k in ('bits', 'fcsr')]
    for image in images:
        fmt = image[-1]
        runs = [records(root, image, m, seen, images=images, runner=runner, width=3,
                        engine=m.removeprefix(prefix)) for m in modes]
        for i in range(36):
            name, a, b, initial = inputs(image, i) if inputs else arguments(image[4:7], fmt, i)
            values = []
            for run in runs:
                guard, result, status = run[i*3:i*3+3]
                fields = [r['name'] for r in (guard, result, status)]
                if (fields != [name+'::'+f for f in ('completion', 'result', 'fcsr')]
                        or guard['observed'] or status['detail'] != initial
                        or (fmt == 's' and result['detail'])):
                    raise ValueError(f'bad record {image} {name}')
                bits = result['aux'] if fmt == 's' else (result['aux'] << 32) | result['detail']
                values.extend([hex(bits), hex(status['aux'])])
            yield [image, name, hex(a), hex(b), hex(initial), *values]


def score(path):
    with path.open() as f:
        rows = list(csv.DictReader(f))
    expected = {(im, *arguments(im[4:7], im[-1], i)) for im in IMAGES for i in range(36)}
    found = {(r['image'], r['packet'], *(int(r[k], 16) for k in ('a', 'b', 'initial'))) for r in rows}
    if expected != found or len(rows) != len(expected):
        raise ValueError('incomplete, duplicate or altered input matrix')
    for im in IMAGES:
        for mode in MODES[:2]:
            pairs = [(r[mode+'_bits'] == r[t+'_bits'], r[mode+'_fcsr'] == r[t+'_fcsr'])
                     for r in rows if r['image'] == im for t in MODES[2:]]
            yield im, mode, len(pairs), sum(x for x, y in pairs), sum(y for x, y in pairs), pairs.count((True, True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    parser.add_argument('--score', action='store_true')
    args = parser.parse_args()
    out = csv.writer(sys.stdout, lineterminator='\n')
    if args.score:
        out.writerow(['image', 'mode', 'n', 'bits', 'fcsr', 'joint'])
        out.writerows(score(args.path))
    else:
        out.writerows(reduce_runs(args.path))
