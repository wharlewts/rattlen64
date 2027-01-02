"""Recompute VI field counts from the raw panel and pinned receipts."""
import argparse
from collections import Counter
import json
from pathlib import Path
from compare_vi import summarize
from inventory import HERE, vi, video


def metrics(fields):
    result = Counter()
    for f in fields:
        raw = f.get('dual_nonempty_raw_equal', False)
        colored = f['nonblack_pixels'] > 0
        result.update(fields=1, empty=int(not f['pixels']), nonblack=int(colored),
                      nonempty_black=int(f['pixels'] > 0 and not colored),
                      dual_raw=int(raw), dual_raw_nonblack=int(raw and colored),
                      alpha_differences=f['alpha_differences'])
    return result


def verify(folder, summary):
    doc = json.loads((HERE / 'video.json').read_text(), object_pairs_hook=vi.unique_keys)
    if video() != doc:
        raise ValueError('input drift')
    panel = [json.loads(line, object_pairs_hook=vi.unique_keys)
             for line in summary.read_text().splitlines()]
    totals = {}
    for row, suite in zip(panel, doc['vi'], strict=True):
        path = folder / suite['name']
        if summarize(path, suite, row['receipt_sha256']) != row:
            raise ValueError('receipt summary mismatch')
        data = json.loads((path / 'receipt.json').read_text(), object_pairs_hook=vi.unique_keys)
        if vi.fingerprint(path / 'receipt.json') != row['receipt_sha256']:
            raise ValueError('changed receipt')
        totals.setdefault(row['reference'], Counter()).update(metrics(data['fields']))
    return totals


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('summary', type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.folder, args.summary), indent=2))
