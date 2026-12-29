"""Predict paired Count sums from the software model's initial RDRAM service phase."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

from critical_pair import inventory, LAYOUTS, plan
from critical_phase_score import VISITS

PERIOD = 1500
FILL = 40
REFRESH = 60
HEADER = 'layout observer visit rdram_service count count_half rom_sha256 total tally marker data'.split()


def charges(start, count):
    """Each conflict loop primes outside the interval and requests inside it."""
    if not 0 <= start < PERIOD or not 0 <= count <= 2048:
        raise ValueError('invalid starting phase or length')
    result = 0
    for _ in range(count):
        before = (start + FILL) % PERIOD
        result += int(before + FILL >= PERIOD)
        start = (before + FILL) % PERIOD
    return result


def prediction(layout, start, count):
    hot = count * (10 if layout.kind == 'p' else 9)
    refreshes = charges(start, count)
    return hot + (count * FILL + refreshes * REFRESH if layout.conflict else 0)


def check(stream):
    reader = csv.DictReader(stream, strict=True)
    if reader.fieldnames != HEADER:
        raise ValueError('wrong header')
    n = plan()['iterations']
    remaining = {(name, observer, str(visit)): row[key]
                 for name, row in inventory().items() for visit in VISITS
                 for observer, key in [('normal', 'rom_sha256'), ('silent', 'silent_sha256')]}
    differences = []
    checked = 0
    for row in reader:
        key = row['layout'], row['observer'], row['visit']
        if None in row or None in row.values() or key not in remaining or row['rom_sha256'] != remaining.pop(key):
            raise ValueError('wrong source or repeated visit')
        if (row['marker'] != '0' or row['data'] != '0' or not 0 <= int(row['tally']) <= n
                or not 0 <= int(row['count']) < 2**32 or row['count_half'] not in ('true', 'false')):
            raise ValueError('invalid sample')
        predicted = prediction(LAYOUTS[key[0]], int(row['rdram_service']), n)
        if int(row['total']) != predicted:
            differences.append(dict(key=key, predicted=predicted, actual=int(row['total'])))
        checked += 1
    if remaining:
        raise ValueError('missing visits')
    return dict(checked=checked, differences=differences)


def compare_hardware(stream, costs):
    from critical_pair_score import trials
    from critical_phase_score import collect_trials
    rows = collect_trials(stream, trials(False))
    accepted = dict(hot=[], conflict=[])
    outside = dict(hot=0, conflict=0)
    for (name, repeat), row in rows.items():
        layout = LAYOUTS[name]
        key = 'conflict' if layout.conflict else 'hot'
        base = 2048 * (10 if layout.kind == 'p' else 9)
        possible = {base + 2048*FILL + k*REFRESH for k in costs} if layout.conflict else {base}
        for case in VISITS:
            if row[f'data_{case}'] or row[f'marker_{case}'] or row[f'ones_{case}'] > 2048:
                raise ValueError('failed physical marker or data check')
            total = row[f'sum_{case}']
            if total in possible:
                accepted[key].append([name, repeat, case, total])
            else:
                outside[key] += 1
    return dict(outside=outside, inside=accepted)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('samples', type=Path)
    parser.add_argument('--hardware', type=Path)
    args = parser.parse_args()
    with args.samples.open(newline='') as stream:
        report = check(stream)
    report['charges_by_initial_phase_count'] = dict(Counter(charges(i, 2048) for i in range(PERIOD)))
    if args.hardware:
        with args.hardware.open(newline='') as stream:
            report['hardware'] = compare_hardware(stream, report['charges_by_initial_phase_count'])
    print(json.dumps(report, indent=2))
    raise SystemExit(bool(report['differences']))
