"""Report the frozen Count visibility checks separately from the clock residual."""
import argparse
import csv
import json
from pathlib import Path

from restore_phase import inventory
from restore_score import collect
from restore_transfer_score import read


def signed(word):
    n = int(word, 16)
    return n if n < 0x80000000 else n - 0x100000000


def score(row, prediction):
    first, hot = signed(row['before2011']), signed(row['before'])
    c = first - hot
    checks = dict(hot_count=hot == int(prediction['hot_count']),
                  count_delta=int(prediction['dc_min']) <= c <= int(prediction['dc_max']))
    out = dict(layout=row['layout'], repeat=int(row['repeat']), first_count=first,
               hot_count=hot, count_delta=c)
    if prediction['detail'] == 'Cause':
        checks['cause'] = row['cause2011'] == row['cause'] == '00008000'
    else:
        a, b = (int(row[k], 16) & 0xffffff for k in ('cause2011', 'cause'))
        d = a - b
        out.update(first_ticks=a, hot_ticks=b, tick_delta=d)
        checks['intervals'] = 0 < a <= 1024 and 0 < b <= 1024
        checks['tick_delta'] = int(prediction['dd_min']) <= d <= int(prediction['dd_max'])
        if prediction['residual_max']:
            residual = abs(4*c - 3*d)
            out.update(residual=residual, residual_match=residual <= int(prediction['residual_max']))
    out['misses'] = [k for k, ok in checks.items() if not ok]
    if not out.get('residual_match', True):
        out['misses'].append('residual')
    return out


def summarize(trials):
    controls = [t for t in trials if 'tick_delta' not in t]
    residuals = [t['residual_match'] for t in trials if 'residual' in t]
    return dict(trials=len(trials), matches=sum(not t['misses'] for t in trials),
                controls_match=all(not t['misses'] for t in controls),
                count_matches=sum(not {'hot_count', 'count_delta'}.intersection(t['misses'])
                                  for t in trials),
                residual_trials=len(residuals), residual_matches=sum(residuals),
                observations=trials)


def report(rows, calibration_only=False):
    groups = ('calibration',) if calibration_only else ('calibration', 'held')
    frozen = {n: p for n, p in inventory().items() if p['group'] in groups}
    observed = collect(rows, frozen.keys(), frozen)
    result = {}
    for group in groups:
        trials = [score(observed[name, r], p) for name, p in frozen.items()
                  if p['group'] == group for r in '123']
        result[group] = summarize(trials)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('observations', type=Path)
    parser.add_argument('--calibration-only', action='store_true',
                        help='require only the 12 calibration records and reject held-out rows')
    args = parser.parse_args()
    try:
        with args.observations.open(newline='') as stream:
            scores = report(read(stream), args.calibration_only)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    print(json.dumps(scores, indent=2))
