#!/usr/bin/env python3
"""Pin the full linked mask sweep, including the original 1037 sequence."""
from pathlib import Path
import re
import struct

from check_sp import KERNEL as SP
from ip import GAPS

BASE = 0x80000690
STORES = (0x728, 0x8A8, 0xA28, 0xBA8, 0xD28, 0xEA8, 0x1028, 0x11C8)


def trial(row, gap):
    def pending(index):
        return [0x8D980008, 0x33180001, 0xAC980000 | (row+index)*4]

    def mask(index):
        return [0x8D98000C, 0xAC980000 | (row+index)*4]

    def cause(index, count):
        return [0]*count + [0x40186800, 0, 0x33180400, 0xAC980000 | (row+index)*4]

    return [
        0x340F00AE, 0xAD0F0010, 0x340F0555, 0xAD8F000C, 0, 0,
        *pending(0), *cause(1, 2), 0x340F0002, 0xAD8F000C, *mask(2),
        0x340F0010, 0xAD0F0010, *pending(3), *cause(4, 2),
        0x340F0001, 0xAD8F000C, *cause(5, gap), *pending(6),
        *mask(7), *cause(8, 2), 0x340F0002, 0xAD8F000C, *cause(9, 8),
        0x340F0008, 0xAD0F0010, *pending(10), *cause(11, 8),
        0x340F0001, 0xAD8F000C, *mask(12),
    ]


def expected_kernel():
    words = [0x3C08A404, 0x3C0CA430, 0x3C0F4950, 0x35EF3031, 0xAC8F0000]
    for i, (store, gap) in enumerate(zip(STORES, GAPS, strict=True)):
        # 31 instructions precede the mask-clear SW within each trial.
        start = ((0x80000000 + store - BASE) // 4) - 31
        if start < len(words):
            raise ValueError('overlapping IP trials')
        words.extend([0] * (start-len(words)))
        words.extend(trial(1 + 13*i, gap))
    words.extend([0x03E00008, 0])
    kernel = struct.pack('>803I', *words)
    begin, end = 0x800009F8 - BASE, 0x80000A50 - BASE
    if kernel[begin:end] != SP[begin:end]:
        raise ValueError('original SP interrupt sequence changed')
    return kernel


KERNEL = expected_kernel()


def check_image(disassembly, rom):
    symbols = re.findall(r'^([0-9a-f]{8}) <(probe_ip(?:_end)?)>:$', disassembly, re.M)
    if symbols != [(f'{BASE:08x}', 'probe_ip'), (f'{BASE+len(KERNEL):08x}', 'probe_ip_end')]:
        raise ValueError('missing, duplicate or relocated IP kernel')
    offset = 0x1000 + BASE - 0x80000400
    if rom[offset:offset+len(KERNEL)] != KERNEL:
        raise ValueError('IP kernel machine words changed')
    return BASE


if __name__ == '__main__':
    for name in ('next_ip', 'next_ip-silent'):
        path = Path(__file__).resolve().parent / 'build' / name
        check_image(path.with_suffix('.dis').read_text(), path.with_suffix('.z64').read_bytes())
    print(f'next_ip pair: {len(KERNEL)//4} words checked at {BASE:#x}')
