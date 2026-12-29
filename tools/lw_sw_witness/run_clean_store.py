"""Exercise every aligned clean SW miss offset and verify the exact fault signatures."""
import json

from run_clean_miss import DC, FAULTS as LW_FAULTS, MEM, campaign

FIELDS = 'pre payload refill regs pc tag mask others memory counters'.split()
STORE = '0x2B => vi_write_u32(n64, vaddr, p, val as u32, t.cached),'
MASK = 'line.written_mask = line.written_mask | (1u16 << (off as u32));'
FAULTS = {
    'high-half': (MEM, STORE, STORE.replace('val as', '(val >> 32) as'), ['payload']),
    'next-word': (MEM, STORE, STORE.replace('vaddr, p,', 'vaddr, p ^ 4,'), ['payload', 'refill', 'mask']),
    'clobber-rt': (MEM, STORE, '0x2B => { vi_write_u32(n64, vaddr, p, val as u32, t.cached); '
                   'n64.cpu.write_gpr(rt, 0); }', ['regs']),
    'drop-dirty': (DC, 'line.dirty = true;', 'line.dirty = false;', ['tag']),
    'drop-mask': (DC, MASK, 'line.written_mask = 0;', ['mask']),
    'stale-refill': (DC, 'line.data = data;', 'line.data = [0x31; 16];', ['refill']),
    **{k: LW_FAULTS[k] for k in ('skip-pc', 'neighbor', 'instruction', 'ram', 'double-fill')},
}


def check_store(result, expected):
    if result.returncode:
        raise RuntimeError(result.stderr[-2000:])
    rows = []
    for off in (0, 4, 8, 12):
        values = ['clean_sw', str(off)]
        for field in FIELDS:
            values.extend([field, 'false' if field in expected else 'true'])
        rows.append(' '.join(values))
    if result.stdout.splitlines() != rows:
        raise ValueError(f'unexpected SW witness output: {result.stdout!r}')
    return rows


if __name__ == '__main__':
    print(json.dumps(campaign('clean_store.rt', FAULTS, check_store), indent=2))
