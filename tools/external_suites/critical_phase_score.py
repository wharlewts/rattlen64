"""Reduce and score the Count phase controls against the frozen plan."""
import argparse
import csv
import json
from pathlib import Path
import re
import sys

from critical_phase import LAYOUTS, inventory, plan
from critical_word_score import inside, subtract, classify
from differential_replay import digest
from masked_capture import require, sealed, verify, wire
from timer_prefix import KEYS


VISITS = (2011, 2015)
FIELDS = ('sum', 'ones', 'marker', 'data')
WORDS = tuple(f'{field}_{case}' for case in VISITS for field in FIELDS)
HEADER = ('layout', 'rom_sha256', 'repeat', 'digest', *WORDS)


def trials(calibration_only):
    images = inventory()
    repeats = plan()['repeats']
    return {(name, str(i)): image['rom_sha256'] for name, image in images.items()
            if not calibration_only or image['group'] == 'calibration'
            for i in range(1, repeats+1)}


def reduce_runs(root, calibration_only=False):
    yield from reduce_trials(root, trials(calibration_only))


def reduce_trials(root, expected):
    seen = set()
    yield HEADER
    for (name, repeat), image in expected.items():
        evidence, files = sealed(root/f'{name}-{repeat}')
        nonce = verify(evidence, files, image, 'next_order')
        require(nonce not in seen, 'repeated nonce')
        seen.add(nonce)
        records = wire(files, nonce)
        pairs = dict(zip(KEYS, records))
        words = [f'{v:08x}' for case in VISITS for i in (0, 1) for v in pairs[case, i]]
        yield [name, image, repeat, digest(records), *words]


def collect(stream, calibration_only):
    return collect_trials(stream, trials(calibration_only))


def collect_trials(stream, expected):
    remaining = dict(expected)
    reader = csv.DictReader(stream, strict=True)
    require(reader.fieldnames == list(HEADER), 'unexpected critical phase header')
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


def individual(layout, total, ones, marker, data, limits):
    checks = dict(marker=marker == 0, data=data == 0, total=inside((total, total), limits['sum_bounds']))
    if not layout.marked:
        checks['unused'] = ones == 0
    elif layout.kind == 'l':
        n = limits['iterations']
        checks['locked'] = ones <= n and min(ones, n-ones) <= limits['locked_minority_max']
    else:
        checks['balance'] = inside((ones, ones), limits['balanced_ones_bounds'])
    if not layout.conflict:
        if layout.kind in 'lmb':
            checks['phase_relation'] = abs(total - 4*limits['iterations'] - ones) <= limits['hot_phase_residual_max']
        if layout.kind in 'umvb':
            checks['hot'] = inside((total, total), limits['hot_sum_bounds'])
        if layout.kind == 'p':
            checks['padded'] = inside((total, total), limits['pad_sum_bounds'])
    return [k for k, status in checks.items() if not status]


def family(name, sums, limits, prefix="cp"):
    hot = [sums[f'{prefix}-{name}{o}-hot'] for o in (0, 8)]
    skew = subtract(hot[1], hot[0])
    excess = [subtract(sums[f'{prefix}-{name}{o}-miss'], h) for o, h in zip((0, 8), hot)]
    contrast = subtract(excess[1], excess[0])
    bound = limits['hot_skew_max']
    controls = inside(skew, (-bound, bound)) and all(
        inside(x, limits['miss_excess_bounds']) for x in excess)
    return dict(hot_skew=skew, excess0=excess[0], excess8=excess[1], contrast=contrast,
                controls=controls, candidate=classify(contrast, limits))


def span(values):
    return min(values), max(values)


def visit(values, case, limits, calibration_only):
    totals, tallies, errors = {}, {}, []
    for (name, repeat), row in sorted(values.items()):
        sample = [row[f'{k}_{case}'] for k in FIELDS]
        totals.setdefault(name, []).append(sample[0])
        tallies.setdefault(name, []).append(sample[1])
        missed = individual(LAYOUTS[name], *sample, limits)
        if missed:
            errors.append([name, repeat, missed, sample])
    sums = {k: span(v) for k, v in totals.items()}
    ones = {k: span(v) for k, v in tallies.items()}
    families = {k: family(k, sums, limits) for k in ('um' if calibration_only else 'umvb')}
    pads = {o: subtract(sums[f'cp-p{o}-hot'], sums[f'cp-m{o}-hot']) for o in (0, 8)}
    reference = {'m': 'u', 'b': 'v'}
    observer = {name: subtract(v, sums['cp-'+reference[name[3]]+name[4:]])
                for name, v in sums.items() if name[3] in reference}
    bound = limits['observer_max']
    controls = dict(individual=not errors,
                    padding=all(inside(x, limits['pad_gain_bounds']) for x in pads.values()),
                    observer=all(inside(x, (-bound, bound)) for x in observer.values()),
                    families=all(f['controls'] for f in families.values()))
    labels = {f['candidate'] for f in families.values()}
    label = labels.pop() if all(controls.values()) and len(labels) == 1 else 'unresolved'
    return dict(sums=sums, ones=ones, errors=errors, pad_gains=pads, observer=observer,
                families=families, controls=controls, classification=label)


def report(stream, calibration_only=False):
    limits = plan()
    data = collect(stream, calibration_only)
    visits = {k: visit(data, k, limits, calibration_only) for k in VISITS}
    labels = {v['classification'] for v in visits.values()}
    result = labels.pop() if not calibration_only and len(labels) == 1 else 'unresolved'
    return dict(trials=len(data), denominator=limits['iterations'], calibration_only=calibration_only,
                visits=visits, classification=result)


def command(description, reduce_runs, report):
    parser = argparse.ArgumentParser(description=description)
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
    command(__doc__, reduce_runs, report)
