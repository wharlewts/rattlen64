#!/usr/bin/env python3
"""Check all linked cache and SP DMA instructions against independent encodings."""
from pathlib import Path
import re
import struct

from join import BASE, EXPECTED

IDLE = [0x34021000, 0x8D630018, 0x10600005, 0x2442FFFF,
        0x1440FFFC, 0, 0x03E00008, 0xACA00000]
SEED = [0x24840018, 0xBD010000, 0xBD010010, 0xAD2D0000, 0xAD390004, 0xAD2D0008,
        0xAD39000C, 0xAD390010, 0xAD392000]
PULL = [0x34020120, 0xAD620000, 0xAD6A0004, 0x34020007, 0xAD620008, *IDLE]
CPU, RAM = 0x8D020000, 0x8D220000
DIRTY, WB, INVALIDATE, BOTH = 0xAD0E0000, 0xBD190000, 0xBD110000, 0xBD150000


def sample(i, load):
    return [load, 0xAC820000 + i*4]


def bank(first, address, old):
    def point(n):
        pc = EXPECTED[first+n, 5]
        return [0x3C028000, 0x24420000 | (pc & 0xFFFF), 0xAC820014]

    def push(n, offset, count):
        return [0x34020100, 0xAD620000, 0x25420000 + offset, 0xAD620004,
                0x34030000 + count-1, *point(n), 0xAD63000C, *IDLE]

    high = address >> 16
    return [
        0x3C0A0000 | high, 0x354A8000, 0x3C088000, 0x010A4025, 0x3C09A000, 0x012A4825,
        0x3C06A000 | (high ^ 0x40), 0x34C68000, 0x3C0D0000 | (old >> 16), 0x35AD0000 | (old & 65535),

        *SEED, DIRTY, *sample(0, CPU), *sample(1, RAM), *PULL, *sample(2, 0x8D820120),
        *point(0), WB, *sample(3, RAM), *PULL, *sample(4, 0x8D820120),

        *SEED, *sample(0, CPU), *push(1, 0, 16), *sample(1, CPU), *sample(2, RAM),
        INVALIDATE, *sample(3, CPU), *sample(4, CPU+12),

        *SEED, DIRTY, *push(2, 0, 16), *sample(0, CPU), *sample(1, RAM),
        *sample(2, CPU+8192), *sample(3, RAM), *sample(4, RAM+12),

        *SEED, DIRTY, *push(3, 8, 8), *sample(0, CPU+8), *sample(1, RAM+8),
        *sample(2, RAM+12), WB, *sample(3, RAM+8), *sample(4, RAM),

        *SEED, DIRTY, *push(4, 0, 8), *sample(0, CPU), *sample(1, RAM),
        INVALIDATE, *sample(2, CPU), *sample(3, RAM), *sample(4, CPU+4),

        *SEED, DIRTY, BOTH+8192, *sample(0, RAM), INVALIDATE+8192, *sample(1, CPU),
        *sample(2, RAM), *point(5), 0xBD012000, *sample(3, RAM), 0xAD2F0000, *sample(4, CPU),

        *SEED, 0xA10E0000, 0xA50E0006, 0xA90E000A, 0xB90E000D, *sample(0, RAM),
        *point(6), BOTH, *sample(1, RAM), *sample(2, RAM+4), *sample(3, RAM+8), *sample(4, RAM+12),

        *SEED, 0xAD39FFFC, 0x8D000000, INVALIDATE, *push(7, 0, 8), *sample(0, RAM+65532),
        *sample(1, CPU), *sample(2, CPU+4), *sample(3, CPU+8), *sample(4, RAM+12),

        *SEED, 0x8D000010, DIRTY, *push(8, 16, 8), *sample(0, CPU+16), *sample(1, RAM+16),
        BOTH, *sample(2, RAM), *sample(3, RAM+16), INVALIDATE+16, *sample(4, CPU+20),

        *SEED, 0xACD80000, DIRTY, WB, *sample(0, RAM), *push(9, 0, 16), *sample(1, CPU),
        *sample(2, CPU+8192), *sample(3, RAM), *sample(4, 0x8CC20000),
    ]


KERNEL = struct.pack('>794I',
    0x00802825, 0x3C024A4F, 0x3442494E, 0xAC820000, 0x2484FFEC,
    0x3C0BA404, 0x3C0CA400, 0x34020002, 0xAD620010, *IDLE,
    0x3C0E89AB, 0x35CECDEF, 0x3C0F5566, 0x35EF7788, 0x3C1899AA, 0x3718BBCC,
    0x34197777, 0xAD8F0100, 0xAD980104, 0xAD8E0108, 0xAD8F010C,
    *bank(1060, 0x00268000, 0x13579BDF), *bank(1070, 0x00668000, 0x2468ACE0), 0x03E00008, 0)


def check_image(disassembly, rom):
    symbols = re.findall(r'^([0-9a-f]{8}) <(probe_join(?:_end)?)>:$', disassembly, re.M)
    if symbols != [(f'{BASE:08x}', 'probe_join'), (f'{BASE+len(KERNEL):08x}', 'probe_join_end')]:
        raise ValueError('missing, duplicate or relocated join kernel')
    offset = 0x1000 + BASE - 0x80000400
    if rom[offset:offset+len(KERNEL)] != KERNEL:
        raise ValueError('join kernel machine words changed')
    return BASE


if __name__ == '__main__':
    for name in ('next_join', 'next_join-silent'):
        path = Path(__file__).resolve().parent / 'build' / name
        check_image(path.with_suffix('.dis').read_text(), path.with_suffix('.z64').read_bytes())
    print(f'next_join pair: {len(KERNEL)//4} words checked at {BASE:#x}')
