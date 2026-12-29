"""Reduce and score the warm clean-conflict LW experiment against the frozen plan."""
import argparse
import csv
import json
from pathlib import Path
import re
import sys

from critical_word import ITERATIONS, inventory, plan
from differential_replay import digest
from masked_capture import require, sealed, verify, wire
from timer_prefix import KEYS


VISITS = (2011, 2015)
FIELDS = ('sum', 'prime', 'request', 'other')
WORDS = tuple(f'{field}_{case}' for case in VISITS for field in FIELDS)
HEADER = ('layout', 'rom_sha256', 'repeat', 'digest', *WORDS)


def trials(calibration_only):
    images = inventory()
    repeats = plan()['repeats']
    return {(name, str(i)): image['rom_sha256'] for name, image in images.items()
            if not calibration_only or image['group'] == 'calibration'
            for i in range(1, repeats+1)}


def reduce_runs(root, calibration_only=False):
    seen = set()
    yield HEADER
    for (name, repeat), image in trials(calibration_only).items():
        evidence, files = sealed(root/f'{name}-{repeat}')
        nonce = verify(evidence, files, image, 'next_order')
        require(nonce not in seen, 'repeated nonce')
        seen.add(nonce)
        records = wire(files, nonce)
        pairs = dict(zip(KEYS, records))
        words = [f'{v:08x}' for case in VISITS for i in (0, 1) for v in pairs[case, i]]
        yield [name, image, repeat, digest(records), *words]


def collect(stream, calibration_only):
    remaining = trials(calibration_only)
    reader = csv.DictReader(stream, strict=True)
    require(reader.fieldnames == list(HEADER), 'unexpected critical word header')
    values = {}
    for row in reader:
        require(None not in row and None not in row.values(), 'wrong row width')
        key = row['layout'], row['repeat']
        require(key in remaining, 'duplicate or unexpected trial')
        require(remaining.pop(key) == row['rom_sha256'], 'wrong ROM')
        require(re.fullmatch('[0-9a-f]{64}', row['digest']), 'record digest format')
        require(all(re.fullmatch('[0-9a-f]{8}', row[k]) for k in WORDS), 'word format')
        values[key] = {w: int(row[w], 16) for w in WORDS}
    require(not remaining, 'missing trial')
    return values


def subtract(a, b):
    return a[0] - b[1], a[1] - b[0]


def inside(bounds, allowed):
    return allowed[0] <= bounds[0] <= bounds[1] <= allowed[1]


def classify(contrast, limits):
    neutral = limits['neutral_max']
    signed = limits['signed_effect_min']
    if inside(contrast, (-neutral, neutral)):
        return 'neutral'
    if contrast[0] >= signed:
        return 'upper_delay'
    if contrast[1] <= -signed:
        return 'reverse_delay'
    return 'unresolved'


def family(name, sums, limits):
    suffix = f'cw-{name}'
    hot = [sums[f'{suffix}{o}-hot'] for o in (0, 8)]
    skew = subtract(hot[1], hot[0])
    excess = [subtract(sums[f'{suffix}{o}-miss'], h) for o, h in zip((0, 8), hot)]
    contrast = subtract(excess[1], excess[0])
    bound = limits['hot_skew_max']
    controls = inside(skew, (-bound, bound)) and all(
        inside(x, limits['miss_excess_bounds']) for x in excess)
    return dict(hot_skew=skew, excess0=excess[0], excess8=excess[1], contrast=contrast,
                controls=controls, candidate=classify(contrast, limits))


def visit(values, case, limits, calibration_only):
    sums, errors = {}, []
    for (name, repeat), row in sorted(values.items()):
        sums.setdefault(name, []).append(row[f'sum_{case}'])
        for key in FIELDS[1:]:
            word = row[f'{key}_{case}']
            if word:
                errors.append([name, repeat, key, f'{word:08x}'])
    bounds = {n: (min(v), max(v)) for n, v in sums.items()}
    families = {k: family(k, bounds, limits) for k in ('ap' if calibration_only else 'apb')}
    gains = {k[4:]: subtract(v, bounds['cw-a'+k[4:]]) for k, v in bounds.items()
             if k.startswith('cw-p')}
    controls = (not errors and all(inside(x, limits['sum_bounds']) for x in bounds.values())
                and all(inside(x, limits['pad_gain_bounds']) for x in gains.values())
                and all(f['controls'] for f in families.values()))
    labels = {f['candidate'] for f in families.values()}
    label = labels.pop() if controls and len(labels) == 1 else 'unresolved'
    return dict(sums=bounds, errors=errors, pad_gains=gains, families=families,
                controls=controls, classification=label)


def report(stream, calibration_only=False):
    limits = plan()
    data = collect(stream, calibration_only)
    visits = {k: visit(data, k, limits, calibration_only) for k in VISITS}
    labels = {v['classification'] for v in visits.values()}
    result = labels.pop() if not calibration_only and len(labels) == 1 else 'unresolved'
    return dict(trials=len(data), denominator=ITERATIONS, calibration_only=calibration_only,
                visits=visits, classification=result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('reduce', 'score'))
    parser.add_argument('path', type=Path)
    parser.add_argument('--calibration-only', action='store_true')
    args = parser.parse_args()
    try:
        if args.command == 'reduce':
            rows = list(reduce_runs(args.path, args.calibration_only))
            csv.writer(sys.stdout, lineterminator='\n').writerows(rows)
        else:
            with args.path.open(newline='') as stream:
                print(json.dumps(report(stream, args.calibration_only), indent=2))
    except (OSError, KeyError, ValueError, csv.Error) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
