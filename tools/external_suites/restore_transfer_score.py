"""Score the warm transfer and prefill observations against their frozen predictions."""
import argparse
import csv
import json
from pathlib import Path

from masked_capture import FIELDS, require
from restore import TABLES
from restore_replay import MODELS
from restore_score import collect
import restore_fill
import restore_transfer


COLUMNS = ('layout', 'rom_sha256', 'repeat', 'digest', *FIELDS)
# The transfer table calls the 2015:0 auxiliary word "aux". In the reduced
# observations "before" holds that word even when the guest sampled Cause.
SELECTED = {'aux': 'before', 'cause': 'cause', 'epc1': 'epc1', 'epc2': 'epc2',
            'compare': 'compare'}


def read(stream):
    reader = csv.DictReader(stream, strict=True)
    header = reader.fieldnames or []
    require(len(header) == len(COLUMNS) and set(header) == set(COLUMNS),
            'expected the reduced capture columns exactly once')
    for row in reader:
        require(None not in row and None not in row.values(), 'wrong capture row width')
        yield row


def transfer_scores(rows):
    frozen = restore_transfer.inventory()
    images = {name: frozen[name, 'original'] for name in restore_transfer.HARDWARE}
    observed = collect(rows, images.keys(), images)
    scores = {}
    for model in MODELS:
        misses, full_hits = [], []
        totals = dict.fromkeys(SELECTED, 0)
        for (name, repeat), row in sorted(observed.items()):
            prediction = frozen[name, model]
            changed = []
            for key, column in SELECTED.items():
                if row[column] == prediction[key]:
                    totals[key] += 1
                else:
                    changed.append(key)
            if changed:
                misses.append([name, repeat, changed])
            if row['digest'] == prediction['records_sha256']:
                full_hits.append([name, repeat])
        scores[model] = dict(trials=len(observed), field_matches=totals,
                             selected_matches=len(observed)-len(misses), misses=misses,
                             full_matches=len(full_hits), full_hits=full_hits)
    return scores


def prefill_scores(rows):
    frozen = restore_fill.inventory()
    observed = collect(rows, restore_fill.LAYOUTS.keys(), frozen)
    result = {}
    for group, layouts in [('calibration', restore_fill.GRID), ('held', restore_fill.HOLDOUT)]:
        misses = []
        for name in sorted(layouts):
            for repeat in '123':
                score = restore_fill.score(observed[name, repeat], frozen[name])
                if not score['match']:
                    misses.append([name, repeat, score])
        trials = len(layouts) * 3
        result[group] = dict(trials=trials, matches=trials-len(misses), misses=misses)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--transfer', type=Path, default=TABLES/'restore-transfer-observations.csv')
    parser.add_argument('--prefill', type=Path, default=TABLES/'restore-filled-observations.csv')
    args = parser.parse_args()
    try:
        with args.transfer.open(newline='') as stream:
            transfer = transfer_scores(read(stream))
        with args.prefill.open(newline='') as stream:
            prefill = prefill_scores(read(stream))
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    print(json.dumps(dict(transfer=transfer, prefill=prefill), indent=2))


if __name__ == '__main__':
    main()
