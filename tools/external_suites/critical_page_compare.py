"""Compare warm page observations against paired software profiles, hardware minus software."""
import argparse
import csv
import json
from pathlib import Path
import re
from statistics import median

from critical_page import LAYOUTS, plan
from critical_page_score import controls, trials
from critical_phase_score import FIELDS, VISITS, collect_trials
from masked_capture import require
from restore import PROFILES


def unique_keys(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), 'duplicate pipeline field')
    return obj


def pipeline_rows(stream, selected, runner=None, unresolved=None):
    """Check the four projected samples per layout, ordered by profile then visit."""
    samples = {}
    for line in stream:
        record = json.loads(line, object_pairs_hook=unique_keys)
        if isinstance(record, dict) and 'unresolved' in record:
            extra = record.pop('unresolved')
            require(isinstance(extra, list), 'invalid observer diagnostics')
            if extra:
                require(unresolved is not None, 'observer differences require a report')
                unresolved[record['layout']] = extra
        require(isinstance(record, dict) and set(record) == {
            'layout', 'runner_sha256', 'pipeline', 'samples', 'observer_differences'
        }, 'unexpected replay schema')
        name, digest = record['layout'], record['runner_sha256']
        require(isinstance(name, str) and name in LAYOUTS and name not in samples, 'unexpected replay')
        require(record['pipeline'] is True, 'untimed replay')
        require(isinstance(digest, str) and re.fullmatch('[0-9a-f]{64}', digest), 'bad runner digest')
        if runner is None:
            runner = digest
        require(digest == runner, 'wrong runner')
        rows = record['samples']
        require(isinstance(rows, list) and len(rows) == 4, 'missing profile or visit')
        for row in rows:
            require(isinstance(row, list) and len(row) == 4 and
                    all(type(x) is int and 0 <= x < 2**32 for x in row), 'invalid replay sample')
            total, tally, marker, data = row
            require(total and tally <= 2048 and not marker and not data, 'failed replay control')
        differences = [[case, 0] for i, case in enumerate(VISITS) if rows[i] != rows[i+2]]
        require((not differences or LAYOUTS[name].conflict)
                and record['observer_differences'] == differences, 'inconsistent observer differences')
        samples[name] = {(profile, case): rows[j*2+i] for j, profile in enumerate(PROFILES)
                         for i, case in enumerate(VISITS)}
    require(samples.keys() == selected or samples.keys() == LAYOUTS.keys(), 'incomplete replay')
    return samples, runner


def comparisons(values, samples, selected):
    for name, repeat in selected:
        x = LAYOUTS[name]
        hot = 'cg-a0-pad' if x.pad else f'cg-{x.kind}{x.offset}-hot'
        for case in VISITS:
            hardware = [values[name, repeat][f'{field}_{case}'] for field in FIELDS]
            measured = hardware[0] - values[hot, repeat][f'sum_{case}']
            for profile in PROFILES:
                model = samples[name][profile, case]
                predicted = model[0] - samples[hot][profile, case][0]
                row = dict(layout=name, group=x.group, repeat=repeat, visit=case, profile=profile,
                           hot=hot, conflict=x.conflict, residual=hardware[0]-model[0],
                           hardware_excess=measured, pipeline_excess=predicted,
                           excess_residual=measured-predicted)
                for prefix, data in [('hardware', hardware), ('pipeline', model)]:
                    row.update({f'{prefix}_{k}': v for k, v in zip(FIELDS, data)})
                yield row


def stats(rows, key, tolerance):
    errors = [abs(row[key]) for row in rows]
    return dict(count=len(errors), median=median(errors), maximum=max(errors),
                misses=sum(x > tolerance for x in errors))


def summarize(rows, tolerance):
    result = {}
    for group in ('calibration', 'control', 'held'):
        subset = [r for r in rows if r['group'] == group]
        if not subset:
            continue
        conflicts = [r for r in subset if r['conflict']]
        result[group] = dict(all_trials=stats(subset, 'residual', tolerance),
                             conflicts=stats(conflicts, 'residual', tolerance),
                             excess=stats(conflicts, 'excess_residual', tolerance))
    return result


def report(observations, pipeline, calibration_only=False, runner=None):
    expected = trials(calibration_only)
    values = collect_trials(observations, expected)
    unresolved = {}
    samples, digest = pipeline_rows(pipeline, {name for name, _ in expected}, runner, unresolved)
    rows = list(comparisons(values, samples, expected))
    limits = plan()
    visits = {}
    for case in VISITS:
        gate = controls(values, case, limits)
        summary = {profile: summarize([r for r in rows if r['visit'] == case and r['profile'] == profile],
                                      limits['tolerance']) for profile in PROFILES}
        visits[case] = dict(controls=gate, profiles=summary)
    return dict(unresolved=unresolved, runner_sha256=digest, trials=len(values), tolerance=limits['tolerance'],
                residual='hardware minus pipeline', visits=visits, rows=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('observations', type=Path)
    parser.add_argument('pipeline', type=Path)
    parser.add_argument('--calibration-only', action='store_true')
    parser.add_argument('--runner-sha256')
    parser.add_argument('--rows', type=Path, help='write all repeat rows separately as decimal CSV')
    args = parser.parse_args()
    try:
        with args.observations.open(newline='') as obs, args.pipeline.open() as replay:
            result = report(obs, replay, args.calibration_only, args.runner_sha256)
        if args.rows:
            rows = result.pop('rows')
            with args.rows.open('x', newline='') as out:
                writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator='\n')
                writer.writeheader()
                writer.writerows(rows)
        print(json.dumps(result, indent=2))
    except (OSError, KeyError, ValueError, csv.Error) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
