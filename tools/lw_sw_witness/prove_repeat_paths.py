"""Compare the single-path and six-path Repeat proofs in fresh caches."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from prove_cached import diagnose
from prove_repeat_lw import EXTENDED, PATCHED, sources, materialize
from run_clean_miss import mutate
from run_repeat_paths import FAULTS
from run_repeat_lw import FAULTS as LEGACY


def panel():
    return [(side, name) for side in ('prior', 'new') for name in ('intact', *FAULTS)] + [
        ('new', name) for name in LEGACY]


def verdict(owner, rc, output):
    try:
        return diagnose(owner, rc == 0, rc, output)
    except ValueError as err:
        if rc != 101 or 'unrecognized diagnostic' not in str(err):
            raise
        return 'unclassified'


def prove(source, name, jobs, log):
    with TemporaryDirectory() as work:
        root = Path(work) / 'crates'
        shutil.copytree(source, root, ignore=shutil.ignore_patterns('target'))
        owner = 'n64'
        if name != 'intact':
            file, old, new, _ = {**FAULTS, **LEGACY}[name]
            owner = file.split('/')[0]
            loc = root / file
            loc.write_text(mutate(loc.read_text(), old, new))
        env = dict(os.environ, ANTT_CACHE_DIR=str(root.parent / 'fresh'), RAYON_NUM_THREADS=str(jobs))
        proc = subprocess.run(['cargo-rattle', 'prove', '-j', str(jobs), '--no-unfold', '--no-cache'],
                              env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                              cwd=root / owner, timeout=900)
        log.write_text(proc.stdout)
        return verdict(owner, proc.returncode, proc.stdout)


def report(results):
    expected = {side + '-' + name for side, name in panel()}
    if set(results) != expected:
        raise ValueError('unexpected panel')
    for side in ('prior', 'new'):
        if results[side + '-intact'] != 'proved':
            raise ValueError('intact proof failed')
    return dict(prior=PATCHED, new=EXTENDED, results=results)


if __name__ == '__main__':
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('logs', type=Path)
    cli.add_argument('--jobs', type=int, default=4)
    cli.add_argument('--workers', type=int, default=1)
    args = cli.parse_args()
    if min(args.jobs, args.workers) < 1:
        cli.error('expected positive worker counts')
    args.logs.mkdir()
    with TemporaryDirectory() as work:
        _, prior = sources(Path(work))
        extended = materialize(Path(work) / 'extended', EXTENDED)

        def run(pair):
            side, name = pair
            source = prior if side == 'prior' else extended
            key = side + '-' + name
            return key, prove(source, name, args.jobs, args.logs / (key + '.log'))

        with ThreadPoolExecutor(args.workers) as pool:
            print(json.dumps(report(dict(pool.map(run, panel()))), indent=2, sort_keys=True))
