"""Test whether both ways of changing the prime bank reduce conflict cost."""
from critical_expansion import LAYOUTS, inventory, plan
from critical_phase_score import command, inside, reduce_trials, subtract
from critical_pair_score import samples, summarize, trial_map


def trials(calibration_only):
    return trial_map(inventory(), plan()['repeats'], calibration_only)


def reduce_runs(root, calibration_only=False):
    yield from reduce_trials(root, trials(calibration_only))


def rank(interval, limits):
    bound = limits['neutral_max']
    signed = limits['signed_effect_min']
    if inside(interval, (-bound, bound)):
        return 'neutral'
    if interval[1] <= -signed:
        return 'faster'
    if interval[0] >= signed:
        return 'slower'
    return 'unresolved'


def residuals(values, case):
    # Pre-registered separately at 3b56859. No effect on the primary contrast.
    by_state = {}
    for (name, repeat), row in sorted(values.items()):
        state = LAYOUTS[name].state
        if state == 'hot':
            continue
        measured = row[f'sum_{case}']
        predicted = 102400 if state == 'same' else 87040
        delta = measured - predicted
        by_state.setdefault(state, []).append(dict(layout=name, repeat=repeat,
                                                  delta=delta, pipeline=measured-103652,
                                                  inside=abs(delta) <= 1024))
    return by_state


def visit(values, case, limits, calibration_only):
    sums, ones, errors = samples(values, case, limits, LAYOUTS)
    groups = {}
    labels = set()
    for kind in ('x' if calibration_only else 'xy'):
        hot, same, split, remote = (sums[f'ce-{kind}0-{s}'] for s in ('hot', 'same', 'split', 'remote'))
        excess = [subtract(v, hot) for v in (same, split, remote)]
        controls = all(inside(x, limits['miss_excess_bounds']) for x in excess)
        contrasts = [subtract(split, same), subtract(remote, same), subtract(remote, split)]
        ranks = [rank(x, limits) for x in contrasts]
        labels.update(ranks[:2])
        groups[kind] = dict(excess=excess, controls=controls, split_same=contrasts[0],
                            remote_same=contrasts[1], remote_split=contrasts[2], ranks=ranks)
    valid = not errors and all(g['controls'] for g in groups.values())
    decision = labels.pop() if valid and len(labels) == 1 else 'unresolved'
    return dict(sums=sums, ones=ones, errors=errors, groups=groups,
                residuals=residuals(values, case), classification=decision)


def report(stream, calibration_only=False):
    result = summarize(stream, calibration_only, plan(), trials(calibration_only), visit)
    ranks = {g['ranks'][2] for v in result['visits'].values() for g in v['groups'].values()}
    valid = all(not v['errors'] and all(g['controls'] for g in v['groups'].values())
                for v in result['visits'].values())
    result['remote_vs_split'] = ranks.pop() if valid and not calibration_only and len(ranks) == 1 else 'unresolved'
    rows = [item for v in result['visits'].values() for bucket in v['residuals'].values() for item in bucket]
    passed = sum(item['inside'] for item in rows)
    result['transfer'] = dict(passed=passed, total=len(rows),
                              classification='within_band' if not calibration_only and valid
                              and passed == len(rows) else 'unresolved')
    return result


if __name__ == '__main__':
    command(__doc__, reduce_runs, report)
