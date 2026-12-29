"""Quantify active minus blank in normal warm VI probes with identical timed code."""
from critical_vi import inventory, LAYOUTS
from critical_phase_score import VISITS, collect_trials, command, reduce_trials, span, subtract


def trials():
    return {(name, str(i)): row['rom_sha256'] for name, row in inventory().items()
            for i in range(1, 4)}


def reduce_runs(root, calibration_only=False):
    if calibration_only:
        raise ValueError('no calibration group')
    yield from reduce_trials(root, trials())


def visit(data, case):
    groups, errors = {}, []
    for (name, repeat), row in sorted(data.items()):
        layout = LAYOUTS[name]
        total, tally, marker, load = [row[f'{key}_{case}'] for key in ('sum', 'ones', 'marker', 'data')]
        if marker or load or tally > 2048:
            errors.append([name, repeat, 'mask or tally'])
        excess = total - 18432
        if not (32768 <= excess <= 393216 if layout.conflict else excess == 0):
            errors.append([name, repeat, 'sum'])
        groups.setdefault(layout.state, {}).setdefault(layout.mode, []).append(total)
    comparisons = {}
    for state, modes in groups.items():
        on, off = modes['active'], modes['blank']
        delta = [a-b for a, b in zip(on, off, strict=True)]
        lo, hi = subtract(span(on), span(off))
        effect = 'unresolved'
        if not errors:
            if lo > 1024:
                effect = 'active_slower'
            elif hi < -1024:
                effect = 'active_faster'
            elif lo >= -1024 and hi <= 1024:
                effect = 'inside_band'
        comparisons[state] = dict(sums=modes, differences=delta, bounds=[lo, hi], result=effect)
    return dict(errors=errors, comparisons=comparisons)


def report(stream, calibration_only=False):
    if calibration_only:
        raise ValueError('no calibration group')
    data = collect_trials(stream, trials())
    visits = {k: visit(data, k) for k in VISITS}
    results = {}
    for state in ('hot', 'x13', 'x20'):
        labels = {v['comparisons'][state]['result'] for v in visits.values()}
        results[state] = labels.pop() if len(labels) == 1 else 'unresolved'
    return dict(trials=len(data), visits=visits, results=results)


if __name__ == '__main__':
    command(__doc__, reduce_runs, report)
