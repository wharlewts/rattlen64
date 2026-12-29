#!/usr/bin/env python3
"""Reconstruct operands and all linked words independently of the assembler."""
from pathlib import Path
import re
import struct


def inputs():
    """Adjacent encodings across the cutoff, then tininess at half an ulp."""
    for width, fraction, cutoff in ((32, 23, 26), (64, 52, 58)):
        sign = 1 << (width - 1)
        for magnitude in ((cutoff << fraction) - 1, cutoff << fraction):
            for first in (magnitude, magnitude | sign):
                yield width, 0, first, first ^ sign
    for width, fraction, bias in ((32, 23, 127), (64, 52, 1023)):
        for sign in (0, 1 << (width - 1)):
            yield width, 2, sign | (1 << fraction), (bias << fraction) - 1


def expected_kernel():
    words = [0x44480000, 0, 0xAC880000, 0x24840004, 0x3C0B0100]
    for width, funct, first, second in inputs():
        for fd, bits in ((2, first), (4, second)):
            a, b, c, d = struct.unpack('>4H', bits.to_bytes(8, 'big'))
            words.extend([0x3C080000 | a, 0x35080000 | b, 0x0008403C,
                          0x3C090000 | c, 0x35290000 | d, 0x0009483C,
                          0x0009483E, 0x01094025, 0x44A80000 | (fd << 11)])
        fmt = 17 if width == 64 else 16
        op = 0x44000000 | (fmt << 21) | (4 << 16) | (2 << 11) | (6 << 6) | funct
        for rm in range(4):
            words.extend([0x35680800 | rm, 0x44C8F800, 0, 0, op, 0, 0,
                          0x44283000, 0x4449F800, 0])
            if width == 64:
                words.extend([0x0008503E, 0xAC8A0000, 0x24840004])
            words.extend([0xAC880000, 0xAC890004, 0x24840008])
    words.extend([0x44C0F800, 0, 0, 0x03E00008, 0])
    return struct.pack(f'>{len(words)}I', *words)


KERNEL = expected_kernel()


def check_image(disassembly, rom):
    symbols = re.findall(r'^([0-9a-f]{8}) <(probe_edge(?:_end)?)>:$', disassembly, re.M)
    if [name for _, name in symbols] != ['probe_edge', 'probe_edge_end']:
        raise ValueError('missing or duplicate COP1 boundary symbols')
    start, end = (int(addr, 16) for addr, _ in symbols)
    if start % 16 or not 0x80000400 <= start < end <= 0x8000F400 or end - start != len(KERNEL):
        raise ValueError('unexpected COP1 boundary kernel bounds')
    offset = 0x1000 + start - 0x80000400
    if rom[offset:offset + len(KERNEL)] != KERNEL:
        raise ValueError('COP1 boundary kernel machine words changed')
    return start


if __name__ == '__main__':
    addresses = set()
    for name in ('next_edge', 'next_edge-silent'):
        path = Path(__file__).resolve().parent / 'build' / name
        addresses.add(check_image(path.with_suffix('.dis').read_text(), path.with_suffix('.z64').read_bytes()))
    if len(addresses) != 1:
        raise ValueError('COP1 boundary kernels linked at different addresses')
    print(f'next_edge pair: {len(KERNEL)//4} words checked at {addresses.pop():#x}')
