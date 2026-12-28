"""Build Count restore pairs from locally supplied Window 20 k4 controls."""
import argparse
import csv
from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

import timer_prefix

HERE = Path(__file__).resolve().parent
TABLES = HERE.parents[1] / 'docs/validation'
sys.path.insert(0, str(HERE.parents[1] / 'tests/hw_probes'))
try:
    import mkz64
finally:
    sys.path.pop(0)

OFFSET = 0x1960 + 0xe64 - 0x400
BLOCK = struct.Struct('>19I')
PROFILES = ('next_order', 'next_order-silent')


@dataclass(frozen=True)
class Layout:
    distance: int
    gap: int
    passes: int = 1
    branch: bool = True
    ack: int = 0
    observe: bool = True
    upper: int = -1
    cause_slot: int = 0

    @property
    def sample(self):
        if self.cause_slot:
            return self.cause_slot
        if not self.observe:
            return 0
        return self.gap - (2 if self.ack == self.gap - 1 else 1)


# Cases 2011 and 2015 share code. The latter executes the same loop hot.
CALIBRATION = {
    'base': Layout(4, 9, passes=2, observe=False),
    'pair9': Layout(4, 9, passes=2),
    'single9': Layout(4, 9, observe=False),
    'gap8': Layout(4, 8),
    'gap9': Layout(4, 9),
    'gap10': Layout(4, 10),
    'gap11': Layout(4, 11),
    'early9': Layout(4, 9, ack=8),
    'late9': Layout(4, 9, ack=10),
    'early11': Layout(4, 11, ack=10),
    'late11': Layout(4, 11, ack=12),
    'short8': Layout(3, 8),
}
HOLDOUT = {
    'flat9': Layout(4, 9, branch=False),
    'flat10': Layout(4, 10, branch=False),
    'long11': Layout(5, 11),
    'long12': Layout(5, 12),
}


@dataclass(frozen=True)
class Clock:
    iterations: int
    target: int


CLOCKS = {
    f'{op}{count // 1000}': Clock(count, reg)
    for op, reg in [('nop', 0), ('count', 9), ('compare', 11)]
    for count in (60_000, 30_000)
}


# Compare is written directly before Count. The straight-line target-zero
# control has the same instruction schedule as both nonzero targets.
SHIFTED = {
    label + str(gap): Layout(4, gap, branch=False, upper=upper)
    for label, upper in [('zero', 0), ('mid', 0x4000), ('high', 0x8000)]
    for gap in (8, 9, 10)
}
# A second Cause read at slot 14 follows each initial sample.
VISIBILITY = {
    'before9': Layout(4, 9, cause_slot=8),
    'after8': Layout(4, 8, cause_slot=9),
    'after10': Layout(4, 10, cause_slot=11),
    **{f'cause9d{d}': Layout(4, 9, cause_slot=9+d) for d in range(1, 5)},
    'preclear9': Layout(4, 9, ack=8, cause_slot=10),
    **{f'clear9d{d}': Layout(4, 9, ack=10, cause_slot=10+d) for d in range(1, 4)},
}


@dataclass(frozen=True)
class Nested:
    lead: int
    iterations: int
    spacing: int = 1

    @property
    def tail(self):
        width = 8 if self.iterations else 1 + 3 * self.spacing
        return 12 - self.lead - width


# First DPC_CLOCK read at 0x80000e70 + 4*lead. A zero iteration parameter
# removes the loop. Back-to-back reads bracket the empty interval instead.
NESTED = {
    **{f'dp{0x70 + 4*i:x}{suffix}': Nested(i, count)
       for i in range(1, 5) for suffix, count in [('', 60_000), ('once', 1)]},
    'burst1': Nested(4, 0),
    'burst2': Nested(4, 0, 2),
    'burst3': Nested(0, 0, 3),
}
LAYOUTS = {**CALIBRATION, **HOLDOUT, **CLOCKS, **SHIFTED, **VISIBILITY, **NESTED}
VARIABLE = CLOCKS.keys() | NESTED.keys()


def inventory(path=TABLES/'restore-layouts.csv'):
    result = {}
    with path.open() as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != [
            'layout', 'rom_sha256', 'silent_sha256', 'cold_default', 'cold_pipeline',
            'warm_default', 'warm_pipeline',
        ]:
            raise ValueError('unexpected inventory schema')
        for row in reader:
            name = row.pop('layout')
            if name not in LAYOUTS or name in result or None in row or None in row.values():
                raise ValueError('unknown or duplicate layout')
            for field, value in row.items():
                if name in VARIABLE and field.startswith(('warm_', 'cold_')):
                    if value != '':
                        raise ValueError('clock phase varies with the nonce')
                elif not re.fullmatch('[a-f0-9]{64}', value):
                    raise ValueError('invalid image or output digest')
            result[name] = row
    if result.keys() != LAYOUTS.keys():
        raise ValueError('incomplete layout inventory')
    images = {row[k] for row in result.values() for k in ('rom_sha256', 'silent_sha256')}
    if len(images) != 2 * len(LAYOUTS):
        raise ValueError('duplicate input image')
    return result


def nested_words(layout):
    if layout not in NESTED.values():
        raise ValueError('invalid DPC placement')
    gap = [0] * (layout.spacing - 1)
    body = [0, 0x2529ffff, 0x1520fffd, 0] if layout.iterations else gap
    return BLOCK.pack(0x3c0ca410, 0x34090000 | layout.iterations, 0x400a4800,
                      *([0] * layout.lead), 0x8d8d0010, *gap, 0x8d8e0010,
                      *body, 0x8d980010, *gap, 0x8d8f0010, *([0] * layout.tail),
                      0x030ec023, 0x01ed7823, 0x40805800, 0x408a4800)


def clock_words(layout):
    if layout.iterations not in (30_000, 60_000) or layout.target not in (0, 9, 11):
        raise ValueError('invalid clock control')
    return BLOCK.pack(0x3c0ba440, 0x3c0ca410, 0x34090000 | layout.iterations,
                      0x400a4800, 0x8d6d0010, 0x8d8e0010, 0x3c080800,
                      {0: 0, 9: 0x40884800, 11: 0x40885800}[layout.target],
                      0x2529ffff, 0x1520fffd, 0, 0x8d980010, 0x8d6f0010,
                      0x000d6c00, 0x030ec023, 0x01ed7825, 0x40805800, 0x408a4800, 0)


def expected(layout):
    """Independent word-level check, including branch target and delay slot."""
    if isinstance(layout, Nested):
        return nested_words(layout)
    if isinstance(layout, Clock):
        return clock_words(layout)
    x = layout
    if (x.distance not in (3, 4, 5) or x.gap not in range(8, 13)
            or x.passes not in (1, 2) or (not x.branch and x.passes != 1)
            or x.ack not in (0, x.gap - 1, x.gap + 1)
            or (x.cause_slot and x not in VISIBILITY.values())
            or (x.observe and x.sample < 7)):
        raise ValueError('invalid restore layout')
    slots = [0] * 14
    slots[x.gap] = 0x408a4800
    if x.ack:
        slots[x.ack] = 0x40805800
    if x.sample:
        slots[x.sample] = 0x400f6800 if x.cause_slot else 0x400f4800
    prefix = (0x24090000 - x.distance, 0x34090000 | x.passes, 0x400a4800, 0)
    if x.upper != -1:
        if x not in SHIFTED.values():
            raise ValueError('invalid translated timer control')
        prefix = (0x3c0b0000 | x.upper, 0x25690000 - x.distance, 0x400a4800, 0x408b5800)
    return BLOCK.pack(*prefix, 0x40884800, 0x400b4800, 0x400c4800,
                      0x400d4800, 0x400e4800, 0x2529ffff if x.upper == -1 else 0,
                      0x1520fff8 if x.branch else 0, *slots[7:], 0x40186800)


def assemble(layout):
    words = expected(layout)
    if isinstance(layout, Nested):
        source = HERE/'restore_dp.S'
        config = dict(ITERATIONS=layout.iterations, LEAD=layout.lead,
                      SPACING=layout.spacing, TAIL=layout.tail)
    elif isinstance(layout, Clock):
        source = HERE/'restore_clock.S'
        config = dict(ITERATIONS=layout.iterations, TARGET=layout.target)
    else:
        source = HERE/'restore.S'
        config = dict(DISTANCE=layout.distance, PASSES=layout.passes,
                      BRANCH=int(layout.branch), GAP=layout.gap,
                      ACK=layout.ack, SAMPLE=layout.sample, UPPER=layout.upper,
                      CAUSE=int(bool(layout.cause_slot)))
    flags = [v for k, n in config.items() for v in ('--defsym', f'{k}={n}')]
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['mips-linux-gnu-as', '-EB', '-mabi=32', '-march=vr4300',
                        *flags, '-o', 'code.o', source], cwd=tmp, check=True)
        subprocess.run(['mips-linux-gnu-objcopy', '-O', 'binary', '-j', '.text',
                        'code.o', 'code.bin'], cwd=tmp, check=True)
        blob = (Path(tmp)/'code.bin').read_bytes()
    if blob not in (words, words + bytes(4)):
        raise ValueError('assembled words or padding differ')
    return words


def controls(root):
    result = {}
    for profile in PROFILES:
        name = profile + '.z64'
        data = (root/name).read_bytes()
        if hashlib.sha256(data).hexdigest() != timer_prefix.IMAGES['k4/' + name]:
            raise ValueError('wrong k4 ROM')
        if data[OFFSET:OFFSET+BLOCK.size] != expected(CALIBRATION['base']):
            raise ValueError('wrong loop location')
        result[profile] = data
    return result


def build(base, layout, words):
    if words != expected(layout):
        raise ValueError('unexpected replacement')
    out = bytearray(base)
    out[OFFSET:OFFSET+BLOCK.size] = words
    struct.pack_into('>II', out, 16, *mkz64.compute_cic6102_crc(out))
    return bytes(out)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('k4', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    bases = controls(args.k4)
    pinned = inventory()
    args.output.mkdir()
    for name, layout in LAYOUTS.items():
        code = assemble(layout)
        (args.output/name).mkdir()
        for profile, base in bases.items():
            image = build(base, layout, code)
            key = 'silent_sha256' if profile.endswith('-silent') else 'rom_sha256'
            if hashlib.sha256(image).hexdigest() != pinned[name][key]:
                raise ValueError(f'unexpected {name} {profile} image')
            (args.output/name/(profile+'.z64')).write_bytes(image)
            print(name, profile, hashlib.sha256(image).hexdigest())
