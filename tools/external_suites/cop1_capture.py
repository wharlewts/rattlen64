"""Compare the COP1 boundary images on the warm runner and sealed lab captures."""
import argparse
import csv
import json
from pathlib import Path
import sys

from masked_capture import sealed, verify, wire, require
from timer_prefix import replay

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tests/hw_probes'))
from cop1_boundary import PROFILES, SITE, packets

KEYS = [(3200 + i, j) for i in range(32) for j in range(4)]
RECORDS = [(case, index, 0) for case, index in KEYS]
FIELDS = ('result', 'exceptions', 'fcsr', 'cause', 'epc')


def extract(name, rows):
    require(len(rows) == len(KEYS), 'truncated COP1 trace')
    for i in range(0, len(rows), 4):
        guard, value, status, trap = rows[i:i+4]
        require(guard == (0, 0), 'completion guard')
        if name == 'mulraw':
            result = f'{value[0]:08x}{value[1]:08x}'
            count, epc = trap
        else:
            result = f'{value[0]:08x}'
            count, epc = value[1], trap[0]
            require(trap[1] == SITE, 'conversion address')
        require(count in (0, 1) and epc == (SITE if count else 0), 'unexpected trap site')
        yield [result, str(count), f'{status[0]:08x}', f'{status[1]:08x}', f'{epc:08x}']


def hardware(root, name, image, rep, seen):
    evidence, blobs = sealed(root / f'{name}-{rep}')
    nonce = verify(evidence, blobs, image, name, KEYS)
    require(nonce not in seen, 'duplicate nonce')
    seen.add(nonce)
    cases = json.loads(blobs['manifest.json'])['cases']
    inputs = [list(p) for p in packets(name) for _ in range(4)]
    require([c['inputs']['packet'] for c in cases] == inputs, 'input drift')
    return wire(blobs, nonce, KEYS)


def compare(root, images, runner, profiles=PROFILES):
    seen = set()
    yield ['profile', 'rom_sha256', 'id', 'a', 'b_or_guard', 'initial',
           *(f'{mode}_{field}' for mode in ('default', 'pipeline', '1', '2', '3')
             for field in FIELDS)]
    for name in profiles:
        image = PROFILES[name][2]
        rom = images / (name + '.z64')
        sims = [replay(runner, rom, image, mode, True, warm=True, records=RECORDS)
                for mode in (False, True)]
        captures = [hardware(root, name, image, rep, seen) for rep in range(1, 4)]
        runs = [list(extract(name, rows)) for rows in sims + captures]
        for i, (a, lo, b, low, initial) in enumerate(packets(name)):
            yield [name, image, 3200+i, f'{a:08x}{lo:08x}', f'{b:08x}{low:08x}',
                   f'{initial:08x}', *(v for run in runs for v in run[i])]


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('root', type=Path)
    ap.add_argument('images', type=Path)
    ap.add_argument('warm_runner', type=Path)
    args = ap.parse_args()
    rows = list(compare(args.root, args.images, args.warm_runner.resolve()))
    csv.writer(sys.stdout, lineterminator='\n').writerows(rows)
    raise SystemExit(int(any(r[6:11] * 5 != r[6:] for r in rows[1:])))
