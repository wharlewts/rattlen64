"""Contrast same-bank and split-bank conflict sums with identical D-cache indices."""
from critical_bank import LAYOUTS, inventory, plan
from critical_phase_score import command, inside, reduce_trials, subtract
from critical_pair_score import samples, summarize, trial_map


def trials(calibration_only):
    return trial_map(inventory(), plan()['repeats'], calibration_only)


def reduce_runs(root, calibration_only=False):
    yield from reduce_trials(root, trials(calibration_only))


def contrast(sums, stem, limits):
    hot = sums[stem+'-hot']
    same = sums[stem+'-same']
    split = sums[stem+'-split']
    excess = {k: subtract(v, hot) for k, v in [('same', same), ('split', split)]}
    controls = all(inside(x, limits['miss_excess_bounds']) for x in excess.values())
    # Cancel the common reference before interval subtraction.
    difference = subtract(split, same)
    neutral = limits['neutral_max']
    signed = limits['signed_effect_min']
    label = 'unresolved'
    if inside(difference, (-neutral, neutral)):
        label = 'neutral'
    elif difference[1] <= -signed:
        label = 'split_faster'
    elif difference[0] >= signed:
        label = 'same_faster'
    return dict(excess=excess, split_minus_same=difference, controls=controls, candidate=label)


def visit(values, case, limits, calibration_only):
    sums, ones, errors = samples(values, case, limits, LAYOUTS)
    stems = [f'cb-{kind}{offset}' for kind in ('a' if calibration_only else 'ab') for offset in (0, 8)]
    groups = {stem: contrast(sums, stem, limits) for stem in stems}
    labels = {g['candidate'] for g in groups.values()}
    valid = not errors and all(g['controls'] for g in groups.values())
    decision = labels.pop() if valid and len(labels) == 1 else 'unresolved'
    return dict(sums=sums, ones=ones, errors=errors, groups=groups, classification=decision)


def report(stream, calibration_only=False):
    return summarize(stream, calibration_only, plan(), trials(calibration_only), visit)


if __name__ == '__main__':
    command(__doc__, reduce_runs, report)
