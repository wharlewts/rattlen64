"""Compare two arms sampled alternately in one visit. No calibration subset."""
from critical_interleave import LAYOUTS, inventory
from critical_phase_score import HEADER, VISITS, collect_trials, command, reduce_trials

# Keep the sealed 92-record frame. The previous tally is now a second interval sum.
COLUMNS = tuple(k.replace('ones_', 'second_').replace('sum_', 'first_') for k in HEADER)


def trials():
    return {(name, str(i)): row['rom_sha256'] for name, row in inventory().items()
            for i in range(1, 4)}


def reduce_runs(root, calibration_only=False):
    if calibration_only:
        raise ValueError('no calibration group')
    rows = reduce_trials(root, trials())
    if tuple(next(rows)) != HEADER:
        raise ValueError('changed wire projection')
    yield COLUMNS
    yield from rows


def standard(stream):
    if next(stream, '').strip() != ','.join(COLUMNS):
        raise ValueError('wrong arm columns')
    yield ','.join(HEADER) + '\n'
    yield from stream


def evaluate(table, case):
    errors, deltas = [], {}
    for (name, repeat), row in sorted(table.items()):
        layout = LAYOUTS[name]
        a, b, marker, data = [row[f'{k}_{case}'] for k in ('sum', 'ones', 'marker', 'data')]
        if marker or data:
            errors.append([name, repeat, 'mask'])
        for value, pad in zip((a, b), layout.pads, strict=True):
            excess = value - (18432 + pad*2048)
            if not (32768 <= excess <= 393216 if layout.conflict else excess == 0):
                errors.append([name, repeat, 'interval'])
        delta = a - b if layout.order == '10' else b - a
        deltas.setdefault(name, []).append(delta)
        expected = 0 if layout.order == '00' else 2048
        if abs(delta - expected) > 1024:
            errors.append([name, repeat, 'contrast'])
    return dict(errors=errors, deltas=deltas, classification='unresolved' if errors else 'within_bounds')


def report(stream, calibration_only=False):
    if calibration_only:
        raise ValueError('no calibration group')
    values = collect_trials(standard(iter(stream)), trials())
    return dict(trials=len(values), visits={k: evaluate(values, k) for k in VISITS})


if __name__ == '__main__':
    command(__doc__, reduce_runs, report)
