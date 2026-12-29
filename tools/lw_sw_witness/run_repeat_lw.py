"""Offline MI Repeat setup, dirty LW and guest mode readback."""
from argparse import ArgumentParser
import json

from run_clean_miss import DC, MEM, campaign

FIELDS = 'pre regs pc cache counters wb memory mode readback'.split()
ACTIVE = ['memory']*5 + ['']*3 + ['memory']
MODE = 'mode readback'
CLEAR = '*mode &= !0x80u32;'
ARM = 'if (n64.bus.mi.mode & 0x80) != 0 {\n        dcache_ensure_line_vi_mi('
HIT = 'if existing.valid && existing.tag == tag {'
WRITE = 'dcache_writeback_keep_dirty_mi(cache, rdram, idx, mode);\n    }\n    let line_base'
FAULTS = {
    'bypass-mi': (MEM, ARM, ARM.replace('if (', 'if false && ('),
                  ['memory mode readback']*5 + ['']*3 + ['memory mode readback']),
    'first-half': (DC, 'line.data[8 | ((off & 7) as usize)]', 'line.data[(off & 7) as usize]', ACTIVE),
    # Case 2 omits offset 15, which held 0x49 before the cached SW pair.
    'count-as-length': (DC, '(*mode & 0x7F).wrapping_add(1)', '(*mode & 0x7F).wrapping_add(0)',
                        ['memory', 'memory', '', 'memory', 'memory', '', '', '', 'memory']),
    # Keep wrapping_add nested. Binding it directly to addr renames
    # the generated proof field, causing an unrelated lookup failure.
    'no-row-wrap': (DC, '(base & !0x7FFu32) | (base.wrapping_add(off) & 0x7FF)',
                    '(base & !0xFFFF_FFFFu32) | (base.wrapping_add(off) & 0xFFFF_FFFF)', ['']*3 + ['memory']*2 + ['']*4),
    'sticky-arm': (DC, CLEAR, '*mode &= !0u32;', [MODE]*5 + ['']*3 + [MODE]),
    'erase-count': (DC, CLEAR, '*mode &= !0xFFu32;', [''] + [MODE]*4 + ['']*3 + [MODE]),
    'erase-ebus': (DC, CLEAR, '*mode &= 0x7Fu32;', ['', MODE] + ['']*7),
    'consume-hit': (DC, HIT, HIT + ' ' + CLEAR, ['']*7 + [MODE, '']),
    'consume-clean': (DC, WRITE, WRITE.replace('}\n', '} else { ' + CLEAR + ' }\n'), ['']*6 + [MODE, '', '']),
}


def validate(result, expected):
    if result.returncode:
        raise RuntimeError(result.stderr[-4000:])
    rows = []
    for k in range(9):
        failed = expected[k].split() if expected else []
        fields = ['repeat_lw', str(k)]
        for key in FIELDS:
            fields.extend([key, 'false' if key in failed else 'true'])
        rows.append(' '.join(fields))
    if result.stdout.splitlines() != rows:
        raise ValueError(f'unexpected repeat LW output: {result.stdout!r}, expected {rows!r}')
    return rows


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', action='store_true')
    args = parser.parse_args()
    print(json.dumps(campaign('repeat_lw.rt', {} if args.baseline else FAULTS, validate), indent=2))
