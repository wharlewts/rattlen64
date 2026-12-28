"""Run negative controls on single-line VIPT D-cache hit contracts."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import tempfile

from proof_jobs import ROOT, run_job, tree_digest

# Mutate only the implementation inside one function. Each substitution is
# type-correct and must fail at the intended postcondition or its proof.
CASES = {
    'read-index': ('read_u8', 'dcache_index(vaddr as u32)', 'dcache_index(paddr)'),
    'read-offset': ('read_u8', 'dcache_offset(paddr)', 'dcache_offset(vaddr as u32)'),
    'read-half': ('read_u16', '(b0 << 8) | b1', '(b1 << 8) | b0'),
    'read-word': ('read_u32', '(b0 << 24) | (b1 << 16)', '(b1 << 24) | (b0 << 16)'),
    'read-double': ('read_u64', '(hi << 32) | lo', '(lo << 32) | hi'),
    'write-index': ('write_u8', 'dcache_index(vaddr as u32)', 'dcache_index(paddr)'),
    'write-offset': ('write_u8', 'dcache_offset(paddr)', 'dcache_offset(vaddr as u32)'),
    'write-dirty': ('write_u8', 'line.dirty = true;', 'line.dirty = false;'),
    'write-mask': ('write_u8', 'line.written_mask |', 'line.written_mask ^'),
    'write-neighbor': ('write_u8', 'line.data[off] = val;',
                       'line.data[off] = val;\n        line.data[off ^ 1] = 0;'),
    'write-half': ('write_u16', '(val >> 8)', '(val >> 0)'),
    'write-word': ('write_u32', '(val >> 24)', '(val >> 16)'),
    'write-double': ('write_u64', '(val >> 32)', '(val >> 0)'),
}


def mutate(source, name):
    access, old, new = CASES[name]
    marker = 'pub fn dcache_' + access + '_vi('
    if source.count(marker) != 1:
        raise ValueError(f'ambiguous function for {name}')
    start = source.index('\n{\n', source.index(marker))
    end = source.index('\n}', start)
    body = source[start:end]
    if body.count(old) != 1:
        raise ValueError(f'ambiguous mutation for {name}')
    return source[:start] + body.replace(old, new) + source[end:]


def rejected(snapshot, name, code, log):
    errors = [line for line in log.splitlines() if line.startswith('error:')]
    verdict = 'error: the theorem of `rattlen64_cache` failed, so nothing is proved'
    if code != 101 or len(errors) != 2 or errors[-1] != verdict:
        return False
    function = 'dcache_' + CASES[name][0] + '_vi'
    obligation = f'dcache-{function}-returns'
    if function.startswith('dcache_read') and function != 'dcache_read_u8_vi':
        source = (snapshot / 'cache/src/dcache.rt').read_text().splitlines()
        n, = (i for i, line in enumerate(source, 1) if line.startswith(f'pub fn {function}('))
        return (errors[0] == f"error: `dcache-{function}` has goals that its tactic doesn't prove"
                and f'--> src/dcache.rt:{n}:1\n' in log and f'{n} | {source[n-1]}\n' in log
                and 'goal returns, line ' in log and f'pub {obligation} ' in log)
    proof = (snapshot / 'cache/proofs/Lib.antt').read_text().splitlines()
    n = proof.index(obligation + ' known =') + 2
    if (not errors[0].endswith('`grind` found no proof.')
            or f'--> proofs/Lib.antt:{n}:5\n' not in log or f'{n} | {proof[n-1]}\n' not in log):
        return False
    log = " ".join(log.split())
    failure = 'the goal fails, where it asks for `'
    if name.startswith('read-'):
        return failure + 'known.if-idx-len.value ≡ get_or {A = ℕ} line.data ' in log
    field = {'write-mask': 'written_mask', 'write-dirty': 'dirty', 'write-index': 'dirty'}.get(name, 'data')
    line = '(get_or known.args.cache.new.dcache (known.args.vaddr % 4294967296 / 16 % 512) line)'
    return failure + line + '.' + field + ' ≡ ' in log


def trial(snapshot, out, name, threads):
    dest = out / name
    dest.mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / 'crates'
        shutil.copytree(snapshot, root)
        path = root / 'cache/src/dcache.rt'
        path.write_text(mutate(path.read_text(), name))
        job = run_job(root, dest, 'cache', 600, threads)
    log = (dest / 'cache.log').read_text(errors='replace')
    passed = rejected(snapshot, name, job.get('exit'), log)
    return dict(name=name, exit=job.get('exit'), rejected=passed)


def check(out, workers, threads):
    if min(workers, threads) < 1:
        raise ValueError('workers and threads must be positive')
    out.mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        snapshot = Path(tmp) / 'crates'
        shutil.copytree(ROOT, snapshot, ignore=shutil.ignore_patterns('target'))
        report = dict(tree=tree_digest(snapshot), cases=[])
        report['baseline'] = run_job(snapshot, out, 'cache', 600, threads)
        if report['baseline']['status'] == 'candidate':
            with ThreadPoolExecutor(workers) as pool:
                jobs = pool.map(lambda name: trial(snapshot, out, name, threads), CASES)
                for row in jobs:
                    print(json.dumps(row), flush=True)
                    report['cases'].append(row)
        if tree_digest(snapshot) != report['tree']:
            raise ValueError('source snapshot changed during checks')
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return len(report['cases']) == len(CASES) and all(row['rejected'] for row in report['cases'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--workers', type=int, default=1)
    parser.add_argument('--threads', type=int, default=4)
    args = parser.parse_args()
    raise SystemExit(int(not check(args.out, args.workers, args.threads)))
