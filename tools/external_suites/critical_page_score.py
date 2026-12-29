"""Score warm clean replacements and fit only the lower-address calibration group."""
from statistics import median

from critical_page import LAYOUTS, inventory, plan
from critical_phase_score import (VISITS, collect_trials, command, inside, reduce_trials,
                                  span, subtract)


def trials(calibration_only):
    return {(name, str(i)): row['rom_sha256'] for name, row in inventory().items()
            if not calibration_only or row['group'] != 'held'
            for i in range(1, plan()['repeats'] + 1)}


def reduce_runs(root, calibration_only=False):
    yield from reduce_trials(root, trials(calibration_only))


def bucket(layout, threshold):
    if layout.bit in (20, 22):
        return 'split'
    if threshold and layout.bit < threshold:
        return 'near'
    return 'same'


def fit(values, case, threshold):
    groups = {}
    for (name, _), row in values.items():
        layout = LAYOUTS[name]
        if layout.group == 'calibration' and layout.conflict:
            key = bucket(layout, threshold)
            groups.setdefault(key, []).append(row[f'sum_{case}'])
    centers = {key: int(median(data)) for key, data in groups.items()}
    loss = sum(abs(x - centers[key]) for key, data in groups.items() for x in data)
    return dict(threshold=threshold, centers=centers, loss=loss)


def controls(values, case, limits):
    sums, errors = {}, []
    for (name, repeat), row in values.items():
        layout = LAYOUTS[name]
        total, tally, marker, data = (row[f'{key}_{case}'] for key in ('sum', 'ones', 'marker', 'data'))
        sums.setdefault(name, []).append(total)
        if marker or data or tally > limits['iterations'] or not inside((total, total), limits['sum_bounds']):
            errors.append([name, repeat, 'measurement'])
        if not layout.conflict:
            if total != limits['padded_hot_sum' if layout.pad else 'hot_sum']:
                errors.append([name, repeat, 'hot'])
        elif not layout.pad:
            excess = total - values[name.split('-x')[0] + '-hot', repeat][f'sum_{case}']
            if not inside((excess, excess), limits['miss_excess_bounds']):
                errors.append([name, repeat, 'excess'])
    gains = {p: subtract(span(sums['cg-a0-' + p]), span(sums['cg-a0-' + ref]))
             for p, ref in [('pad', 'hot'), ('x13pad', 'x13')]}
    for key, interval in gains.items():
        if not inside(interval, limits['pad_gain_bounds']):
            errors.append([key, interval, 'padding'])
    return dict(errors=errors, padding=gains)


def predictions(values, case, limits):
    bank = fit(values, case, None)
    page = min((fit(values, case, t) for t in limits['page_thresholds']), key=lambda m: m['loss'])
    held = {}
    for name, layout in LAYOUTS.items():
        if layout.group != 'held':
            continue
        held[name] = {k: model['centers'][bucket(layout, model['threshold'])]
                      if layout.conflict else limits['hot_sum']
                      for k, model in [('bank', bank), ('page', page)]}
    return dict(bank=bank, page=page, held=held)


def report(stream, calibration_only=False):
    limits = plan()
    values = collect_trials(stream, trials(calibration_only))
    visits = {}
    for case in VISITS:
        fit_result = predictions(values, case, limits)
        gate = controls(values, case, limits)
        scores = {}
        for model in ('bank', 'page'):
            residuals = {name: [values[name, str(i)][f'sum_{case}'] - p[model]
                                for i in range(1, limits['repeats'] + 1)]
                         for name, p in fit_result['held'].items() if not calibration_only}
            errors = [abs(x) for name, rows in residuals.items() if LAYOUTS[name].conflict for x in rows]
            if errors:
                scores[model] = dict(residuals=residuals, conflicts=len(errors), median=median(errors),
                                     maximum=max(errors), misses=sum(x > limits['tolerance'] for x in errors))
        visits[case] = dict(controls=gate, predictions=fit_result, scores=scores)
    return dict(trials=len(values), visits=visits)


if __name__ == '__main__':
    command(__doc__, reduce_runs, report)
