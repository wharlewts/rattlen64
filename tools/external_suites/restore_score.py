"""Score only the fields predicted before the three warm hardware repetitions."""
import argparse
import csv
import json
import re
from pathlib import Path

from masked_capture import FIELDS, require
from restore import CALIBRATION, HOLDOUT, SHIFTED, VISIBILITY, CLOCKS, NESTED, inventory
from restore_replay import MODELS, predictions, clocks, nested

GROUPS = {'calibration': CALIBRATION, 'held': HOLDOUT, 'translated': SHIFTED,
          'visibility': VISIBILITY, 'rate': CLOCKS, 'nested': NESTED}
EXTRA = {'gap9-silent', 'count60-silent'}


def collect(rows, names, images):
    observed = {}
    for row in rows:
        name = row['layout']
        key = name, row['repeat']
        require(name in names and key not in observed, 'unknown or duplicate observation')
        tag = 'silent_sha256' if name.endswith('-silent') else 'rom_sha256'
        require(row['rom_sha256'] == images[name.removesuffix('-silent')][tag], 'wrong ROM')
        require(re.fullmatch('[0-9a-f]{64}', row['digest']) and
                all(re.fullmatch('[0-9a-f]{8}', row[k]) for k in FIELDS), 'word format')
        observed[key] = row
    require(set(observed) == {(n, r) for n in names for r in '123'}, 'missing trial')
    return observed


def score(group, observed, frozen):
    selected = ('before', 'cause', 'epc1', 'epc2')
    if group in ('translated', 'visibility'):
        selected += ('compare',)
    result = {}
    for model in MODELS:
        misses, full = [], 0
        for (name, rep), row in observed.items():
            if name not in GROUPS[group]:
                continue
            prediction = frozen[name, model]
            full += row['digest'] == prediction['records_sha256']
            changed = [key for key in selected if prediction[key] != row[key]]
            if changed:
                misses.append([name, rep, changed])
        result[model] = dict(trials=3 * len(GROUPS[group]), misses=misses, full_matches=full)
    return result


def report(rows, groups):
    images = inventory()
    frozen = predictions(images)
    names = set().union(*(GROUPS[g] for g in groups))
    names |= {n for n in EXTRA if n.removesuffix('-silent') in names}
    observed = collect(rows, names, images)
    result = {}
    for group in groups:
        if group not in ('rate', 'nested'):
            result[group] = score(group, observed, frozen)
            continue
        read = clocks if group == 'rate' else nested
        result[group] = {n: [read(tuple(int(observed[n, r][k], 16)
                                         for k in ('before', 'cause'))) for r in '123']
                         for n in sorted(names) if n.removesuffix('-silent') in GROUPS[group]}
    if 'calibration' in groups:
        result['gap9_silent_drift'] = [
            r for r in '123' if any(observed['gap9', r][k] != observed['gap9-silent', r][k]
                                    for k in ('before', 'cause', 'epc1', 'epc2'))]
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('observations', type=Path)
    parser.add_argument('--groups', nargs='+', choices=GROUPS, default=['calibration', 'held', 'translated', 'rate', 'visibility', 'nested'])
    args = parser.parse_args()
    with args.observations.open() as stream:
        print(json.dumps(report(csv.DictReader(stream), args.groups), indent=2))
