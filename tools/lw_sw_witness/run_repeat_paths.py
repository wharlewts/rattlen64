"""Validate the 24 instruction-overlap cases from synthetic boot and directed faults."""
from argparse import ArgumentParser
from itertools import product
import json

from run_clean_miss import MEM, campaign

LIB = 'n64/src/lib.rt'
FIELDS = 'pre regs pc frame i tag bytes others memory counters wb mode readback'.split()
ROWS = list(product(range(3), range(4), (False, True)))
PREP = '        prepare_dcache_access(n64, vaddr, phys);\n'
WRITE = '        dcache_write_u32_vi(&mut n64.cache, &mut n64.bus.rdram, vaddr, phys, val);'
LOAD = 'else if t.cached && p < RDRAM_REGION_END {'
EXEC = '        exec_word(self, word, cur_pc, was_ds);'
FLIPPED = 'regs tag bytes'
FETCH = 'icache_fetch_u32_vi(&mut self.cache, &self.bus.rdram, cur_pc, p)'
FAULTS = {
    'cached-flag': (LIB, FETCH,
                    FETCH + ' ^ ((self.bus.mi.mode & 0x80) << 22)',
                    [FLIPPED if fetch else '' for fetch, _, _ in ROWS]),
    'store-bypass': (MEM, PREP + WRITE, WRITE,
                     ['memory mode readback' if sw else '' for _, _, sw in ROWS]),
    'store-byte': (MEM, PREP + WRITE,
                   '        let data = if (n64.bus.mi.mode & 0x80) != 0 { val ^ 1 } else { val };\n'
                   + PREP + WRITE.replace('phys, val);', 'phys, data);'),
                   ['bytes' if sw else '' for _, _, sw in ROWS]),
    'store-sticky': (MEM, PREP + WRITE,
                     '        let repeat = (n64.bus.mi.mode & 0x80) != 0;\n' + PREP + WRITE
                     + '\n        if repeat { n64.bus.mi.mode |= 0x80; }',
                     ['mode readback' if sw else '' for _, _, sw in ROWS]),
    'skip-instruction-cache': (LIB, LOAD,
                               'else if t.cached && p < RDRAM_REGION_END && (self.bus.mi.mode & 0x80) == 0 {',
                               [('', FLIPPED, 'i counters')[fetch] for fetch, _, _ in ROWS]),
    'cached-opcode': (LIB, EXEC,
                      '        let selected = if cur_pc < 0xFFFF_FFFF_A000_0000 && (self.bus.mi.mode & 0x80) != 0 { word ^ 0x2000_0000 } else { word };\n'
                      + EXEC.replace('self, word,', 'self, selected,'),
                      [FLIPPED if fetch else '' for fetch, _, _ in ROWS]),
}


def oracle(expected):
    errors = expected or [''] * len(ROWS)
    lines = []
    for (fetch, lane, store), cells in zip(ROWS, errors, strict=True):
        fields = ['repeat', str(fetch), str(store).lower(), str(lane)]
        for key in FIELDS:
            fields.extend([key, 'false' if key in cells.split() else 'true'])
        lines.append(' '.join(fields))
    return lines


def validate(result, expected):
    if result.returncode:
        raise RuntimeError(result.stderr[-4000:])
    rows = result.stdout.splitlines()
    target = oracle(expected)
    for got, want in zip(rows, target, strict=True):
        if got != want:
            raise ValueError(f'got {got!r}, expected {want!r}')
    return rows


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', action='store_true')
    args = parser.parse_args()
    print(json.dumps(campaign('repeat_paths.rt', {} if args.baseline else FAULTS, validate), indent=2))
