"""Strict k=1 cached fetch and data replacement differential controls."""
import hashlib
import json

from run_clean_miss import DC, FAULTS as LW, FILL, LWA, MEM, campaign
from run_clean_store import FAULTS as SW
from run_invalid import FAULTS as INVALID

FIELDS = 'pre regs pc frame i tag bytes others memory counters wb'.split()
ROWS = [(op, fill, path) for op in ('lw', 'sw', 'zero') for path in ('clean', 'invalid', 'dirty', 'alias')
        for fill in ('hit', 'fill')]
IC = 'cache/src/icache.rt'
FETCH = 'let off = icache_offset(aligned_p) & 0x1C;\n    let b0 = line.data[off] as u32;'
FLUSH = '''    if existing.valid && existing.dirty {
        dcache_writeback_keep_dirty_mi(cache, rdram, idx, mode);
    }
'''
REFILL = '''    let line_base = paddr & !0x0Fu32;
    let mut data = [0u8; 16];
    for off in 0usize..16 {
        data[off] = peek_rdram_u8(rdram, line_base.wrapping_add(off as u32));
    }
'''


def predicted(fields, *, only=None, lw='', zero=None):
    return [(zero if op == 'zero' and zero is not None else
             ' '.join(filter(None, [lw if op == 'lw' else '', fields])))
            if only is None or only in (op, fetch, path) else ''
            for op, fetch, path in ROWS]


# The first two faults swap LW and SW on just one fetch path. For the
# ordering fault, writeback still completes but the sampled bytes are stale.
FAULTS = {
    'bypass-hit': (IC, FETCH, FETCH.replace('line.data[off]', 'peek_rdram_u8(rdram, aligned_p)'),
                   predicted('regs tag bytes', only='hit', zero='tag bytes')),
    'decode-old-line': (IC, FETCH, FETCH.replace('line.data', 'existing.data'),
                        predicted('regs tag bytes', only='fill', zero='tag bytes')),
    'evict-clean': (DC, FLUSH, FLUSH.replace(' && existing.dirty', ''), predicted('memory wb', only='clean')),
    'evict-invalid': (*INVALID['evict-invalid'][:3], predicted('bytes memory wb', only='invalid', lw='regs')),
    'refill-before-wb': (DC, FLUSH + REFILL, REFILL + FLUSH, predicted('bytes', only='alias', lw='regs')),
    'skip-writeback': (DC, FLUSH, '', [
        '' if path in ('clean', 'invalid') else 'memory wb' if path == 'dirty'
        else 'regs bytes memory wb' if op == 'lw' else 'bytes memory wb'
        for op, _, path in ROWS]),
    'snoop-writeback': (DC, 'cache.last_wb_addr = base;', 'cache.last_wb_addr = base; '
                        'cache.icache[((base / 32) % 512) as usize].data[4] = line.data[4];',
                        ['i' if path in ('dirty', 'alias') else '' for _, _, path in ROWS]),
    'i-tail': (IC, FILL, FILL + ' cache.icache[idx].data[31] = 0;', predicted('i', only='fill')),
    'zero-extend': (*LW['zero-extend'][:3], predicted('regs', only='lw')),
    'high-half': (*SW['high-half'][:3], predicted('bytes', only='sw')),
    'wrong-tag': (*LW['wrong-tag'][:3], [
        'tag bytes memory counters wb' if op == 'sw' else 'tag counters' for op, _, _ in ROWS]),
    'stale-tail': (DC, 'line.data = data;', 'line.data = data; line.data[15] = existing.data[15];',
                   ['' if path == 'alias' else 'bytes' for _, _, path in ROWS]),
    'missing-sw': (DC, 'line.data[off] = val;', '', predicted('bytes', only='sw')),
    'skip-zero': (MEM, LWA, LWA.replace('let v = vi_read_u32(n64, vaddr, p, cached);',
                                        'let v = if rt == 0 { 0 } else { vi_read_u32(n64, vaddr, p, cached) };'), [
        '' if op != 'zero' else 'tag bytes counters' if path in ('clean', 'invalid')
        else 'tag bytes memory counters wb' if path == 'dirty' else 'tag memory counters wb'
        for op, _, path in ROWS]),
    'neighbor': (*LW['neighbor'][:3], predicted('others')),
    'frame': (*LW['skip-pc'][:2], LW['skip-pc'][1] + ' self.cpu.hi = 0;', predicted('frame')),
    'skip-pc': (*LW['skip-pc'][:3], predicted('pc')),
    'double-fill': (*LW['double-fill'][:3], predicted('counters')),
}


def check_cached(result, expected):
    if result.returncode:
        raise RuntimeError(result.stderr[-2000:])
    lines = result.stdout.splitlines()
    if len(lines) != len(ROWS):
        raise ValueError(f'expected {len(ROWS)} observations, got {len(lines)}')
    failures = {}
    for n, (op, fetch, path) in enumerate(ROWS):
        bad = expected[n].split() if expected else []
        values = [str(n // 8), str(bool(n % 2)).lower(), str((n // 2) % 4)]
        for field in FIELDS:
            values.extend([field, 'false' if field in bad else 'true'])
        if lines[n] != ' '.join(values):
            raise ValueError(f'unexpected {op} {fetch} {path}: {lines[n]!r}, expected {values}')
        if bad:
            failures.setdefault(' '.join(bad), []).append(f'{op}-{fetch}-{path}')
    return {'sha256': hashlib.sha256(result.stdout.encode()).hexdigest(), 'differences': failures}


if __name__ == '__main__':
    print(json.dumps(campaign('cached.rt', FAULTS, check_cached), indent=2))
