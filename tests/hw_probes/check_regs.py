#!/usr/bin/env python3
"""Check both full linked SP register kernels against the command matrix."""
from pathlib import Path
import re
import struct

BASE = 0x80000690


def command(clear, set_):
    """Map signal sets to the SDK's disjoint command pairs."""
    if clear & set_ or not (0 <= clear < 256 and 0 <= set_ < 256):
        raise ValueError('ambiguous or invalid signal command')
    return sum((((clear >> i) & 1) + 2*((set_ >> i) & 1)) << (9+2*i) for i in range(8))


def constant(reg, value):
    return [0x3c000000 | (reg << 16) | (value >> 16),
            0x34000000 | (reg << 21) | (reg << 16) | (value & 0xffff)]


def sample(reg):
    return [0xaca00010 | (reg << 16), 15, 0x8ca80010, 0, 0x31087fff, 0xac880000, 0x24840004]


def expected_kernel():
    irq = [0x8cc80008, 0, 0x31080001, 0xac880000, 0x24840004]
    words = [
        *constant(8, 0x52454731), 0xac880000, 0x24840004, 0x3c05a404, 0x3c06a430,
        *constant(12, command(255, 0)), *constant(13, command(0, 255)),
        0x358900ae, *sample(9), *irq, 0x340a0200, 0x340b0400, 0x340e0008,
    ]
    begin = len(words)
    for reg in (11, 11, 10, 10, 13, 10, 10, 12):
        words.extend(sample(reg))
    displacement = begin - (len(words)+3)
    words.extend([
        0x000a5080, 0x25ceffff, 0x15c00000 | (displacement & 0xffff), 0x000b5880,
        0x34090140, *sample(9), *sample(13),
        *constant(9, command(0x55, 0xaa)), *sample(9),
        *constant(9, command(0xaa, 0x55)), *sample(9),
        *sample(0), *sample(12), 0x340900a0, *sample(9), *irq, 15, 0x03e00008, 0,
    ])
    return struct.pack('>149I', *words)


KERNEL = expected_kernel()


def check_image(disassembly, rom):
    symbols = re.findall(r'^([0-9a-f]{8}) <(probe_regs(?:_end)?)>:$', disassembly, re.M)
    if symbols != [(f'{BASE:08x}', 'probe_regs'), (f'{BASE+len(KERNEL):08x}', 'probe_regs_end')]:
        raise ValueError('missing, duplicate or relocated register kernel')
    offset = 0x1000 + BASE - 0x80000400
    if rom[offset:offset+len(KERNEL)] != KERNEL:
        raise ValueError('SP register kernel machine words changed')
    return BASE


if __name__ == '__main__':
    for name in ('next_regs', 'next_regs-silent'):
        path = Path(__file__).resolve().parent / 'build' / name
        check_image(path.with_suffix('.dis').read_text(), path.with_suffix('.z64').read_bytes())
    print(f'next_regs verified both {len(KERNEL)//4}-word kernels at {BASE:#x}')
