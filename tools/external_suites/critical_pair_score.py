"""Check two-ended paired Count measurements against the pre-capture limits."""
from critical_pair import LAYOUTS, inventory, plan
from critical_phase_score import (FIELDS, VISITS, collect_trials, command, family,
                                  inside, reduce_trials, span, subtract)


def trials(calibration_only):
    return trial_map(inventory(), plan()['repeats'], calibration_only)


def trial_map(images, repeats, calibration_only):
    return {(name, str(i)): image['rom_sha256'] for name, image in images.items()
            if not calibration_only or image['group'] == 'calibration'
            for i in range(1, repeats + 1)}


def reduce_runs(root, calibration_only=False):
    yield from reduce_trials(root, trials(calibration_only))


def individual(layout, total, ones, marker, data, limits):
    checks = dict(marker=marker == 0, data=data == 0, tally=0 <= ones <= limits['iterations'],
                  total=inside((total, total), limits['sum_bounds']))
    if not layout.conflict:
        checks['hot'] = total == limits['padded_hot_sum' if layout.kind == 'p' else 'hot_sum']
    return [name for name, passed in checks.items() if not passed]


def samples(values, case, limits, layouts):
    totals, tallies, errors = {}, {}, []
    for (name, repeat), row in sorted(values.items()):
        sample = [row[f'{k}_{case}'] for k in FIELDS]
        totals.setdefault(name, []).append(sample[0])
        tallies.setdefault(name, []).append(sample[1])
        missed = individual(layouts[name], *sample, limits)
        if missed:
            errors.append([name, repeat, missed, sample])
    sums = {k: span(v) for k, v in totals.items()}
    ones = {k: span(v) for k, v in tallies.items()}
    return sums, ones, errors


def visit(values, case, limits, calibration_only):
    sums, ones, errors = samples(values, case, limits, LAYOUTS)
    groups = {k: family(k, sums, limits, 'cq') for k in ('ap' if calibration_only else 'apb')}
    pads = {suffix: subtract(sums['cq-p'+suffix], sums['cq-a'+suffix])
            for suffix in ('0-hot', '8-hot', '0-miss', '8-miss')}
    controls = dict(individual=not errors,
                    padding=all(inside(x, limits['pad_gain_bounds']) for x in pads.values()),
                    families=all(f['controls'] for f in groups.values()))
    labels = {f['candidate'] for f in groups.values()}
    decision = labels.pop() if all(controls.values()) and len(labels) == 1 else 'unresolved'
    return dict(sums=sums, ones=ones, errors=errors, pad_gains=pads, families=groups,
                controls=controls, classification=decision)


def report(stream, calibration_only=False):
    return summarize(stream, calibration_only, plan(), trials(calibration_only), visit)


def summarize(stream, calibration_only, limits, expected, evaluate):
    data = collect_trials(stream, expected)
    visits = {k: evaluate(data, k, limits, calibration_only) for k in VISITS}
    labels = {v['classification'] for v in visits.values()}
    result = labels.pop() if not calibration_only and len(labels) == 1 else 'unresolved'
    return dict(trials=len(data), denominator=limits['iterations'], calibration_only=calibration_only,
                visits=visits, classification=result)


if __name__ == '__main__':
    command(__doc__, reduce_runs, report)
