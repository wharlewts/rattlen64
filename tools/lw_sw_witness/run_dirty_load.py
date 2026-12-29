"""Check ordinary LW writeback and refill order at six synthetic memory boundaries."""
import json

from run_clean_miss import DC, FAULTS as LW_FAULTS, FILL, campaign

FIELDS = 'pre regs pc tag bytes others memory counters last'.split()
WRITE = 'write_rdram_u8(rdram, base.wrapping_add(off as u32), line.data[off]);'
# Disjoint, alias, partial victim, absent victim, instruction overlap, short refill.
# An out-of-range write should have no memory effect even in the mutated run.
BAD_COPY = ['memory', 'regs bytes memory', 'memory', '', 'memory', '']
FAULTS = {
    'repeat-byte': (DC, WRITE, WRITE.replace('line.data[off]', 'line.data[0]'), BAD_COPY),
    'first-lane-only': (DC, WRITE, 'if off == 0 { ' + WRITE + ' }', BAD_COPY),
    'next-address': (DC, WRITE, WRITE.replace('off as u32', '(off as u32).wrapping_add(1)'), BAD_COPY),
    'wb-count': (DC, 'cache.wb_count = cache.wb_count.wrapping_add(1);',
                 'cache.wb_count = cache.wb_count.wrapping_add(2);', ['counters'] * 6),
    'wb-valid': (DC, 'cache.last_wb_valid = true;', 'cache.last_wb_valid = false;', ['last'] * 6),
    'wb-address': (DC, 'cache.last_wb_addr = base;', 'cache.last_wb_addr = base ^ 16;', ['last'] * 6),
    'zero-extend': (*LW_FAULTS['zero-extend'][:3], ['regs'] * 6),
    'pc': (*LW_FAULTS['skip-pc'][:3], ['pc'] * 6),
    'dirty': (*LW_FAULTS['dirty'][:3], ['tag'] * 6),
    'refill': (DC, 'line.data = data;', 'line.data = data; line.data[15] = 1;', ['bytes'] * 6),
    'neighbor': (*LW_FAULTS['neighbor'][:3], ['others'] * 6),
    'ram': (DC, FILL, FILL + ' rdram[0] = 1;', ['memory'] * 6),
}


def check_dirty(result, expected):
    if result.returncode:
        raise RuntimeError(result.stderr[-2000:])
    rows = []
    for k in range(6):
        failed = expected[k].split() if expected else []
        values = ['dirty_lw', str(k)]
        for field in FIELDS:
            values.extend([field, 'false' if field in failed else 'true'])
        rows.append(' '.join(values))
    if result.stdout.splitlines() != rows:
        raise ValueError(f'unexpected dirty LW output: {result.stdout!r}, expected: {rows!r}')
    return rows


if __name__ == '__main__':
    print(json.dumps(campaign('dirty_load.rt', FAULTS, check_dirty), indent=2))
