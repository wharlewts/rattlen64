"""Run negative controls on VIPT D-cache hit, fill and eviction contracts."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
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
    'write-mask': ('write_u8', 'line.written_mask |', 'line.written_mask &'),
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

# The fault is dormant unless this access changes the writeback counter.
# Suppress a returned value or a stored lane only after a dirty eviction.
DIRTY = {
    'dirty-read-byte': ('read_u8', 'cache.dcache[idx].data[off]', None),
    'dirty-read-half': ('read_u16', '(b0 << 8) | b1', None),
    'dirty-read-word': ('read_u32', '(b0 << 24) | (b1 << 16) | (b2 << 8) | b3', None),
    'dirty-read-double': ('read_u64', '(hi << 32) | lo', None),
    'dirty-write-byte': ('write_u8', 'line.data[off] = val;', 'line.data[off] = corrupt;'),
    'dirty-write-half': ('write_u16', '(val & 0xFF) as u8', '(corrupt & 0xFF) as u8'),
    'dirty-write-word': ('write_u32', '(val & 0xFF) as u8', '(corrupt & 0xFF) as u8'),
    'dirty-write-double': ('write_u64', '(val & 0xFFFF_FFFF) as u32', '(corrupt & 0xFFFF_FFFF) as u32'),
}


def inject(body, name, old, new):
    if name not in DIRTY:
        return body.replace(old, new)
    body = body.replace('\n{\n', '\n{\n    let initial_wb = cache.wb_count;\n', 1)
    if new is None:
        return body.replace(old, 'if cache.wb_count == initial_wb { ' + old + ' } else { 0 }')
    pos = body.rindex('\n', 0, body.index(old))
    branch = '\n    let corrupt = if cache.wb_count == initial_wb { val } else { 0 };'
    return (body[:pos] + branch + body[pos:]).replace(old, new)


# Dispatch to an adjacent virtual index without altering the physical offset or tag.
PHYSICAL = {
    f'physical-{op}-u{bits}': (f'{op}_u{bits}', 'paddr as u64', '(paddr ^ 16) as u64')
    for op in ('read', 'write') for bits in (8, 16, 32, 64)
}
# Corrupt only accesses crossing the line from its last byte.
CROSS = {
    f'cross-read-u{bits}': (f'read_u{bits}', text, f'if dcache_offset(paddr) == 15 {{ 0 }} else {{ {text} }}')
    for bits, text in (
        (16, '(b0 << 8) | b1'),
        (32, '(b0 << 24) | (b1 << 16) | (b2 << 8) | b3'),
        (64, '(hi << 32) | lo'),
    )
}
ALL = {**HITS, **MISSES, **DIRTY, **PHYSICAL, **CROSS}
LANES = {k: v for k, v in ALL.items() if v[0] in ('read_u16', 'read_u32', 'read_u64')}


def target(name):
    access = ALL[name][0]
    if name in PHYSICAL:
        return f'dcache_{access}'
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
    return source[:start] + inject(body, name, old, new) + source[end:]


MISS = 'returns-clause-unnamed-2'
RESIDENT = 'returns-clause-unnamed-3'


def expected_goals(name):
    if name in CROSS:
        return [RESIDENT]
    if name in LANES and name not in DIRTY:
        return ['returns', MISS, RESIDENT]
    if name in HITS or name in PHYSICAL:
        return ['returns', MISS]
    if name in DIRTY:
        return [MISS]
    return [helper_goal(name)]


def helper_goal(name):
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


def missed_field(name, term):
    victim = '(get_or known.args.cache.new.dcache (known.args.vaddr % 4294967296 / 16 % 512) victim)'
    if name in ('read-index', 'read-offset', 'dirty-read-byte'):
        return term == f'known.if-idx-len.value ≡ get_or {victim}.data (known.args.paddr % 16) 0'
    if name == 'dirty-write-byte':
        return bool(re.fullmatch(r'Path ℕ x\d+\.element-line-data\.value known\.args\.val', term))
    if name in ('dirty-write-half', 'dirty-write-word'):
        return bool(re.fullmatch(r'Path ℕ x\d+ \(known\.args\.val % 2 \^ 8\)', term))
    if name == 'dirty-write-double':
        return bool(re.fullmatch(r'Path ℕ x\d+ \(known\.args\.val / 16777216 % 256\)', term))
    if name == 'write-index':
        return bool(re.fullmatch(r'Path Bool true x\d+\.element-value\.value\.dirty', term))
    if name == 'write-dirty':
        return term == victim + '.dirty ≡ true'
    if name == 'write-mask':
        return term == victim + '.written_mask ≡ bit_or 0 (2 ^ (known.args.paddr % 16) % 65536)'
    if name == 'write-offset':
        return term == 'Path ℕ known.args.val (get_or known.args.rdram.new (known.args.paddr / 16 * 16 + j) 0)'
    if name == 'write-neighbor':
        return bool(re.fullmatch(r'Path ℕ x\d+\.element-line-data\.value \(get_or known\.args\.rdram\.new '
                                 r'\(known\.args\.paddr / 16 \* 16 \+ j\) 0\)', term))
    if name == 'write-half':
        return term == 'Path ℕ (bit_and (known.args.val / 2 ^ 0) 255 % 2 ^ 8) (known.args.val / 256 % 2 ^ 8)'
    if name == 'write-word':
        return bool(re.fullmatch(r'Path ℕ x\d+ \(known\.args\.val / 16777216 % 2 \^ 8\)', term))
    if name == 'write-double':
        return bool(re.fullmatch(r'Path ℕ x\d+ \(known\.args\.val / 72057594037927936 % 256\)', term))
    return False


def field_matches(name, goal, term):
    # AnTT also pretty-prints Path as infix equality. Keep operand order,
    # constants, generated names and the complete equation fixed.
    if name == 'fill-byte' and ' ≡ ' in term:
        return term == ('get_or known.after-if-valid-2.rdram known.wrapping_add.result 0 ≡ '
                        'get_or known.after-if-valid-2.rdram ((known.line_base.result + j) % 4294967296) 0')
    if goal != MISS:
        return term.startswith(expected_field(name))
    if name == 'write-half' and ' ≡ ' in term:
        return term == 'bit_and (known.args.val / 2 ^ 0) 255 % 2 ^ 8 ≡ known.args.val / 256 % 2 ^ 8'
    if term.count(' ≡ ') == 1 and 'write-' in name:
        left, right = term.split(' ≡ ')
        if name == 'write-index':
            term = f'Path Bool {left} {right}'
        elif name != 'write-half' and name not in ('write-mask', 'write-dirty'):
            term = f'Path ℕ {left} {right}' if name == 'dirty-write-byte' else f'Path ℕ {left} ({right})'
    return missed_field(name, term)


def explicit(snapshot, name, goal, block):
    obligation = f'dcache-{target(name)}-{goal}'
    proof = (snapshot / 'cache/proofs/Lib.antt').read_text().splitlines()
    start = proof.index(obligation + ' known =') + 1
    stop = next((i for i in range(start, len(proof)) if not proof[i]), len(proof))
    n, = (i + 1 for i in range(start, stop) if proof[i].startswith('    grind '))
    header = block.splitlines()[0]
    if 'grind only (' in proof[n-1]:
        if (not header.endswith('list the hypothesis that the call needs, or take `only` out')
                or 'under `only` the hypotheses are just those that the goal binds: `grind` found no proof.' not in block):
            return False
    elif not header.endswith('`grind` found no proof.'):
        return False
    if f'--> proofs/Lib.antt:{n}:5\n' not in block or f'{n} | {proof[n-1]}\n' not in block:
        return False
    terms = re.findall(r'the goal fails, where it asks for `([^`]+)`', ' '.join(block.split()))
    if len(terms) != 1:
        return False
    return field_matches(name, goal, terms[0])


def resident_double(snapshot, name, block):
    proof = (snapshot / 'cache/proofs/Lib.antt').read_text().splitlines()
    start = proof.index('dcache-dcache_read_u64_vi-' + RESIDENT + ' known =') + 1
    stop = next((i for i in range(start, len(proof)) if not proof[i]), len(proof))
    n, = (i + 1 for i in range(start, stop) if proof[i].startswith('    grind '))
    if f'--> proofs/Lib.antt:{n}:5\n' not in block or f'{n} | {proof[n-1]}\n' not in block:
        return False
    if '`grind` found no proof.' not in block:
        return False
    terms = re.findall(r'the goal fails, where it asks for `([^`]+)`', ' '.join(block.split()))
    if len(terms) != 1:
        return False
    if name == 'read-double':
        return terms[0].startswith('bit_or (known.lo.result * 4294967296 % 18446744073709551616) '
                                   'known.hi.result ≡ bit_or (bit_or (bit_or (bit_or (get_or (get_or ')
    return terms[0].startswith('known.if-dcache_offset-eq15.value ≡ bit_or (bit_or (bit_or (bit_or (get_or (get_or ')


def rejected(snapshot, name, code, log):
    errors = re.split(r'(?=^error:)', log, flags=re.M)[1:]
    verdict = 'error: the theorem of `rattlen64_cache` failed, so nothing is proved'
    if code != 101 or not errors or errors.pop().splitlines()[0] != verdict:
        return False
    function = target(name)
    goals = expected_goals(name)
    if name in ('read-double', 'cross-read-u64'):
        if not errors or not resident_double(snapshot, name, errors.pop(0)):
            return False
        goals.remove(RESIDENT)
        if not goals:
            return not errors
    if name in PHYSICAL or function in ('dcache_read_u16_vi', 'dcache_read_u32_vi', 'dcache_read_u64_vi') or name in (
            'evict-address', 'evict-byte'):
        source = (snapshot / 'cache/src/dcache.rt').read_text().splitlines()
        n, = (i for i, line in enumerate(source, 1) if line.startswith(f'pub fn {function}('))
        header = f"error: `dcache-{function}` has goals that its tactic doesn't prove"
        return (len(errors) == 1 and errors[0].splitlines()[0] == header
                and f'--> src/dcache.rt:{n}:1\n' in log and f'{n} | {source[n-1]}\n' in log
                and re.findall(r'^ +goal (\S+), line ', log, re.M) == goals
                and f'pub dcache-{function}-{goals[0]} ' in log)
    return len(errors) == len(goals) and all(
        explicit(snapshot, name, goal, block) for goal, block in zip(goals, errors))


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


def check(out, workers, threads, suite=ALL):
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
                jobs = pool.map(lambda name: trial(snapshot, out, name, threads), suite)
                for row in jobs:
                    print(json.dumps(row), flush=True)
                    report['cases'].append(row)
        if tree_digest(snapshot) != report['tree']:
            raise ValueError('source snapshot changed during checks')
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return len(report['cases']) == len(suite) and all(row['rejected'] for row in report['cases'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--workers', type=int, default=1)
    parser.add_argument('--threads', type=int, default=4)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--physical-only', action='store_true')
    group.add_argument('--resident-only', action='store_true')
    args = parser.parse_args()
    suite = LANES if args.resident_only else PHYSICAL if args.physical_only else ALL
    raise SystemExit(int(not check(args.out, args.workers, args.threads, suite)))
