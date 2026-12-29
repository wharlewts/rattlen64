"""Recheck the cached host controls against each edited crate's own contracts.

Run python3 -B prove_cached.py --workers 4 --jobs 4 --logs NEW_DIR.
Each process gets an isolated source copy and a fresh proof cache. A tactic
failure means these proofs stopped checking. It does not prove the negation
of a contract. The separate run_cached.py fixture checks actual behavior.

The report points to lines of the owner's proofs/Lib.antt or a function
with generated obligations. The limits field lists tactic search limits,
excluded from failed. Many mutations break lower-level cache or memory
contracts before a step-level proof can even run.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from run_cached import FAULTS
from run_clean_miss import ROOT, mutate, tree_digest


def diagnose(owner, baseline, code, output):
    """Only count recognized proof errors. Never count a limit on its own."""
    errors = re.split(r'^error: ', output, flags=re.M)[1:]
    if baseline:
        success = re.search(r'^ +Proved .*`rattlen64_' + owner + r'` \(', output, re.M)
        if code or errors or not success:
            raise ValueError(f'{owner} baseline did not prove')
        return 'proved'
    marker = f'the theorem of `rattlen64_{owner}` failed, so nothing is proved'
    if code != 101 or not errors or errors.pop().partition('\n')[0] != marker:
        raise ValueError(f'expected {owner} theorem failure')
    failures, limits = [], []
    for block in errors:
        header = block.partition('\n')[0]
        location = re.search(r'^ +--> proofs/Lib\.antt:(\d+):\d+$', block, re.M)
        function = re.fullmatch(r"`([\w-]+)` has goals that its tactic doesn't prove", header)
        if function and re.search(r'^ +goal [^,]+, line \d+', block, re.M):
            failures.append(function[1])
        elif location and header.startswith('prove a part of the goal') and '`grind` stopped at its own limit' in block:
            limits.append(int(location[1]))
        elif location and header.endswith('`grind` found no proof.'):
            failures.append(int(location[1]))
        else:
            raise ValueError(f'unrecognized diagnostic {header}')
    if not failures:
        raise ValueError('no non-limit proof failure')
    return dict(owner=owner, failed=failures, limits=limits)


def run(source, name, jobs, logs):
    with tempfile.TemporaryDirectory(prefix='cached-proof-') as work:
        crates = Path(work) / 'crates'
        shutil.copytree(source, crates, ignore=shutil.ignore_patterns('target'))
        baseline = name in ('cache', 'n64')
        owner = name
        if not baseline:
            file, old, new, _ = FAULTS[name]
            path = crates / file
            path.write_text(mutate(path.read_text(), old, new))
            owner = file.split('/')[0]
        env = dict(os.environ, ANTT_CACHE_DIR=str(Path(work) / 'fresh'), RAYON_NUM_THREADS=str(jobs))
        result = subprocess.run(['cargo-rattle', 'prove', '-j', str(jobs), '--no-unfold', '--no-cache'],
                                cwd=crates / owner, env=env, text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=900)
        if logs:
            (logs / (name + '.log')).write_text(result.stdout)
        try:
            return diagnose(owner, baseline, result.returncode, result.stdout)
        except ValueError as exc:
            raise ValueError(f'{name}: {exc}\n{result.stdout[-1000:]}') from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers', type=int, default=1)
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--logs', type=Path)
    args = parser.parse_args()
    if min(args.workers, args.jobs) < 1:
        parser.error('positive worker and job counts required')
    if args.logs:
        args.logs.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix='cached-source-') as directory:
        source = Path(directory) / 'crates'
        shutil.copytree(ROOT / 'crates', source, ignore=shutil.ignore_patterns('target'))
        report = dict(tree=tree_digest(source), baseline={}, faults={})
        with ThreadPoolExecutor(args.workers) as pool:
            for group, names in [('baseline', ['cache', 'n64']), ('faults', list(FAULTS))]:
                pending = {n: pool.submit(run, source, n, args.jobs, args.logs) for n in names}
                report[group] = {n: task.result() for n, task in pending.items()}
        print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
