"""Replay the fixed dirty LW controls before and after the Repeat overlay."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from prove_cached import diagnose
from run_clean_miss import HERE, ROOT, mutate, tree_digest
from run_repeat_lw import FAULTS

BASE = 'bf20ceca6ba64ddfcae62a6e7902a94bec0dbf6de4fd700cf2c3dd3cf9da74c9'
PATCHED = '252d6fb6be72bcb399c0e72b5d85d6d4b941984d17a5dccf7d5ecb152a429b5a'
OVERLAY = 'fc559d69917062d1634eedde36b77864ba329bcd6c1d112c2eea5a9f0bb95284'


def sources(work, root=ROOT):
    """Private copies only. Accept the recorded base or the recorded result."""
    patch = (HERE / 'repeat-step.patch').read_bytes()
    if sha256(patch).hexdigest() != OVERLAY:
        raise ValueError('overlay changed')
    before, after = (work / v / 'crates' for v in ('before', 'after'))
    direct = tree_digest(root / 'crates') == BASE
    first, second = (before, after) if direct else (after, before)
    shutil.copytree(root / 'crates', first, ignore=shutil.ignore_patterns('target'))
    if tree_digest(first) != (BASE if direct else PATCHED):
        raise ValueError('expected 4fcd348 crates with or without the Repeat overlay')
    shutil.copytree(first, second)
    command = ['git', 'apply', '--no-index'] + ([] if direct else ['--reverse'])
    subprocess.run(command, input=patch, check=True, cwd=second.parent)
    if tree_digest(second) != (PATCHED if direct else BASE):
        raise ValueError('unexpected patched or reconstructed tree')
    return before, after


def prove(source, label, jobs, logs):
    name = label.removeprefix('before-')
    with tempfile.TemporaryDirectory(prefix='repeat-proof-') as work:
        crates = Path(work) / 'crates'
        shutil.copytree(source, crates)
        owner = name
        if name in FAULTS:
            file, old, new, _ = FAULTS[name]
            path = crates / file
            path.write_text(mutate(path.read_text(), old, new))
            owner = file.split('/')[0]
        env = dict(os.environ, ANTT_CACHE_DIR=str(Path(work) / 'fresh'), RAYON_NUM_THREADS=str(jobs))
        result = subprocess.run(['cargo-rattle', 'prove', '-j', str(jobs), '--no-unfold', '--no-cache'],
                                cwd=crates / owner, env=env, text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=900)
        (logs / (label + '.log')).write_text(result.stdout)
        try:
            expected_success = name not in FAULTS or label == 'before-bypass-mi'
            return diagnose(owner, expected_success, result.returncode, result.stdout)
        except ValueError as exc:
            raise ValueError(f'{label}: {exc}, inspect the private log') from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers', type=int, default=1)
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--logs', type=Path, required=True)
    args = parser.parse_args()
    if min(args.workers, args.jobs) < 1:
        parser.error('positive worker and job counts required')
    args.logs.mkdir(parents=True, exist_ok=False)
    report = dict(base=BASE, overlay=OVERLAY, tree=PATCHED)
    with tempfile.TemporaryDirectory(prefix='repeat-sources-') as directory:
        before, after = sources(Path(directory))
        with ThreadPoolExecutor(args.workers) as pool:
            for group, names in [('baseline', ['before-n64', 'cache', 'n64']),
                                 ('faults', ['before-bypass-mi', *FAULTS])]:
                tasks = {n: pool.submit(prove, before if n.startswith('before-') else after,
                                        n, args.jobs, args.logs) for n in names}
                report[group] = {n: task.result() for n, task in tasks.items()}
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
