"""Run negative controls on VIPT D-cache hit, fill and eviction contracts."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import tempfile

from proof_jobs import ROOT, run_job, tree_digest

# Mutate only the implementation inside one function. Each substitution is
# type-correct and must fail at the intended postcondition or its proof.
HITS = {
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


FILL = 'dcache_ensure_line_vi_mi'
WB = 'dcache_writeback_keep_dirty_mi'
MISSES = {
    'fill-tag': (FILL, 'line.tag = tag;', 'line.tag = 0;'),
    'fill-dirty': (FILL, 'line.dirty = false;', 'line.dirty = true;'),
    'fill-mask': (FILL, 'line.written_mask = 0;', 'line.written_mask = 1;'),
    'fill-count': (FILL, 'cache.fill_count.wrapping_add(1)', 'cache.fill_count.wrapping_add(2)'),
    'fill-byte': (FILL, 'line_base.wrapping_add(off as u32)', 'line_base.wrapping_add(0)'),
    'evict-clean': (FILL, 'existing.valid && existing.dirty', 'existing.valid && !existing.dirty'),
    'evict-byte': (WB, 'line.data[off]', 'line.data[0]'),
    'evict-address': (WB, 'base.wrapping_add(off as u32)', 'base.wrapping_add(0)'),
    'repeat-source': (WB, '8 | ((off & 7) as usize)', '0 | ((off & 7) as usize)'),
    'repeat-window': (WB, '(base & !0x7FFu32)', '(base & !0xFFFu32)'),
    'repeat-length': (WB, '(*mode & 0x7F).wrapping_add(1)', '(*mode & 0x7F).wrapping_add(0)'),
    'repeat-consume': (WB, '*mode &= !0x80u32;', '*mode &= !0x40u32;'),
}

ALL = {**HITS, **MISSES}


def target(name):
    access = ALL[name][0]
    return access if name in MISSES else f'dcache_{access}_vi'


def mutate(source, name):
    _, old, new = ALL[name]
    marker = 'pub fn ' + target(name) + '('
    if source.count(marker) != 1:
        raise ValueError(f'ambiguous function for {name}')
    start = source.index('\n{\n', source.index(marker))
    end = source.index('\n}', start)
    body = source[start:end]
    if body.count(old) != 1:
        raise ValueError(f'ambiguous mutation for {name}')
    return source[:start] + body.replace(old, new) + source[end:]


def expected_goal(name):
    if name in ('evict-address', 'evict-byte'):
        return 'loop-off-else-mode-ne0-preserved'
    if name in ('fill-byte', 'repeat-source', 'repeat-window'):
        return 'loop-off-preserved'
    if name.startswith('repeat-'):
        return 'returns-clause-unnamed-7'
    if name in MISSES:
        return 'returns-clause-unnamed-6'
    return 'returns'


def expected_field(name):
    final = '(get_or known.args.cache.new.dcache (known.args.vaddr % 4294967296 / 16 % 512) '
    if name.startswith('read-'):
        return 'known.if-idx-len.value ≡ get_or {A = ℕ} line.data '
    if name.startswith('write-'):
        field = {'write-mask': 'written_mask', 'write-dirty': 'dirty', 'write-index': 'dirty'}.get(name, 'data')
        return final + 'line).' + field + ' ≡ '
    return {
        'fill-tag': final + 'victim).tag ≡ known.args.paddr / 4096',
        'fill-mask': final + 'victim).written_mask ≡ 0',
        'fill-dirty': final + 'victim).dirty ≡ false',
        'fill-count': 'known.args.cache.new.fill_count ≡ (known.args.cache.old.fill_count + 1)',
        'fill-byte': 'Path ℕ (get_or known.after-if-valid-2.rdram known.wrapping_add.result 0)',
        'evict-clean': 'known.args.rdram.new ≡ known.args.rdram.old',
        'repeat-consume': 'known.args.mode.new ≡ bit_and known.args.mode.old 4294967167',
        'repeat-length': 'get_elem? known.args.rdram.new (known.args.cache.new.last_wb_addr / 2048',
        'repeat-source': 'get_elem? known.borrow-write_rdram_u8.new (known.dcache_line_base-base.result / 2048',
        'repeat-window': 'get_elem? known.borrow-write_rdram_u8.new j ≡ get_elem? known.args.rdram.old j',
    }[name]


def rejected(snapshot, name, code, log):
    errors = [line for line in log.splitlines() if line.startswith('error:')]
    verdict = 'error: the theorem of `rattlen64_cache` failed, so nothing is proved'
    if code != 101 or len(errors) != 2 or errors[-1] != verdict:
        return False
    function = target(name)
    goal = expected_goal(name)
    obligation = f'dcache-{function}-{goal}'
    if name in ('read-half', 'read-word', 'read-double', 'evict-address', 'evict-byte'):
        source = (snapshot / 'cache/src/dcache.rt').read_text().splitlines()
        n, = (i for i, line in enumerate(source, 1) if line.startswith(f'pub fn {function}('))
        return (errors[0] == f"error: `dcache-{function}` has goals that its tactic doesn't prove"
                and f'--> src/dcache.rt:{n}:1\n' in log and f'{n} | {source[n-1]}\n' in log
                and f'goal {goal}, line ' in log and f'pub {obligation} ' in log)
    proof = (snapshot / 'cache/proofs/Lib.antt').read_text().splitlines()
    start = proof.index(obligation + ' known =') + 1
    stop = next((i for i in range(start, len(proof)) if not proof[i]), len(proof))
    n, = (i + 1 for i in range(start, stop) if proof[i].startswith('    grind '))
    if (not errors[0].endswith('`grind` found no proof.')
            or f'--> proofs/Lib.antt:{n}:5\n' not in log or f'{n} | {proof[n-1]}\n' not in log):
        return False
    return 'the goal fails, where it asks for `' + expected_field(name) in ' '.join(log.split())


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
                jobs = pool.map(lambda name: trial(snapshot, out, name, threads), ALL)
                for row in jobs:
                    print(json.dumps(row), flush=True)
                    report['cases'].append(row)
        if tree_digest(snapshot) != report['tree']:
            raise ValueError('source snapshot changed during checks')
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return len(report['cases']) == len(ALL) and all(row['rejected'] for row in report['cases'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--workers', type=int, default=1)
    parser.add_argument('--threads', type=int, default=4)
    args = parser.parse_args()
    raise SystemExit(int(not check(args.out, args.workers, args.threads)))
