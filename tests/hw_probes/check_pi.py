#!/usr/bin/env python3
"""Pin every PI instruction and the independent cartridge source bytes."""
from pathlib import Path
import re
import struct

BASE = 0x80000690


def poll(phase, irq=None):
    words = [0x340D1000, 0x8D0E0010, 0x31CF0003]
    if irq is not None:
        words.extend([0x8D380008, 0x33180010, 0x3B190000 | irq, 0x01F97825])
    return words + [
        0x11E00006, 0x25ADFFFF, 0x15A0FFFB if irq is None else 0x15A0FFF7,
        0, 0x34020000 | phase, 0x03E00008, 0xAC820000,
    ]


def transfer(bank, seed, out, phase):
    def status(offset):
        return [0x31CE0007, 0xAC8E0000 + offset, 0xAC980004 + offset]

    def sample(start, count, offset):
        for i in range(count):
            yield 0x8D6C0000 | ((start + 4*i) & 0xFFFF)
            yield 0xAC8C0000 + offset + 4*i

    clear = [0x340C0002, 0xAD0C0010]
    words = [0x3C0A0000 | bank, 0x354A2040, 0x3C0BA000, 0x014B5825,
             *clear, *poll(phase, 0), *status(out)]
    for i in range(8):
        words.extend([0x340C0000 + seed + i, 0xAD6C0000 | ((4*i-8) & 0xFFFF)])
    return words + [
        0x0000000F, *sample(0, 4, out+8),
        0xAD0A0000, 0x3C0C1001, 0xAD0C0004, 0x340C000F, 0xAD0C000C,
        *poll(phase+1, 16), *status(out+24), *sample(-8, 8, out+32),
        *clear, *poll(phase+2, 0), *status(out+64),
    ]


KERNEL = struct.pack(
    '>227I', 0x3C08A460, 0x3C09A430, 0x3C025049, 0x34423031, 0xAC820000,
    *poll(1), *transfer(0x27, 0x4100, 4, 2), *transfer(0x67, 0x6200, 76, 5),
    0x03E00008, 0,
)


def check_sentinel(rom):
    if rom[0x10000:0x10010] != bytes.fromhex('cafebabe 1337c0de 0badf00d faceb00c'):
        raise ValueError('missing or incorrect PI cartridge source')


def check_image(disassembly, rom):
    symbols = re.findall(r'^([0-9a-f]{8}) <(probe_pi(?:_end)?)>:$', disassembly, re.M)
    if symbols != [(f'{BASE:08x}', 'probe_pi'), (f'{BASE+len(KERNEL):08x}', 'probe_pi_end')]:
        raise ValueError('missing, duplicate or relocated PI kernel')
    offset = 0x1000 + BASE - 0x80000400
    if rom[offset:offset+len(KERNEL)] != KERNEL:
        raise ValueError('PI kernel machine words changed')
    # The pre-packaging validator supplies a zero header plus the payload.
    if any(rom[:0x1000]) or len(rom) >= 0x10000:
        check_sentinel(rom)
    return BASE


if __name__ == '__main__':
    for name in ('next_pi', 'next_pi-silent'):
        path = Path(__file__).resolve().parent / 'build' / name
        rom = path.with_suffix('.z64').read_bytes()
        check_image(path.with_suffix('.dis').read_text(), rom)
        check_sentinel(rom)
    print(f'next_pi pair: {len(KERNEL)//4} words checked at {BASE:#x}, 16 source bytes')
