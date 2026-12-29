#!/usr/bin/env python3
"""Check the complete instruction stream, including COP0 hazards and branch slots."""
from pathlib import Path
import re
import struct


def expected_kernel():
    words = [0x3C084350, 0x35085531]

    def save(reg):
        words.extend([0xAC800000 | (reg << 16), 0x24840004])

    def write(reg, val):
        words.extend([0x3C080000 | (val >> 16), 0x35080000 | (val & 0xFFFF),
                      0x40880000 | (reg << 11), 0, 0, 0])

    def read(reg, mask=None):
        words.extend([0x40090000 | (reg << 11), 0])
        if mask is not None:
            words.append(0x31290000 | mask)
        save(9)

    save(8)
    write(6, 31)
    for reg in (6, 1, 1):
        read(reg)
    write(6, 0)
    read(6)
    for reg, values in [(0, (0, 31, 32, 63)),
                        (5, [((4**i) - 1) << 13 for i in range(7)]),
                        (26, (0, 85, 170, 255)), (28, (0x0ABCDEC0, 0)), (29, (0,)),
                        (11, (0x55555555, 0xAAAAAAAA, 0xFFFFFFFF, 0))]:
        for value in values:
            write(reg, value)
            read(reg)
        if reg in (0, 5, 26):
            write(reg, 0)
    read(12, 0xFF01)
    write(9, 0xFFFFFC00)
    write(11, 0x400)
    words.extend([0x340A1000, 0x40096800, 0, 0x31298000, 0x15200003, 0x254AFFFF,
                  0x1540FFFA, 0])
    save(9)
    read(11)
    write(11, 0x70001234)
    read(13, 0x8000)
    words.extend([0x3C088024, 0x35086800, 0x3C0989AB, 0x3529CDEF,
                  0xAD09000C, 0xC10A000C, 0, 0x254B0001, 0xE10B000C, 0, 0x8D0C000C])
    for reg in (10, 11, 12):
        save(reg)
    read(17)
    words.extend([0x3C091234, 0x35295679, 0x0009483C, 0x6529FFFF,
                  0xFD090018, 0xD10A0018, 0, 0x654B0001, 0xF10B0018, 0, 0xDD0C0018,
                  0x000A683E, 0x000C703E])
    for reg in (13, 10, 11, 14, 12):
        save(reg)
    read(17)
    for software in (1, 2, 3, 0):
        write(13, software << 8)
        read(13, 3 << 8)
    words.extend([0x03E00008, 0])
    return struct.pack(f'>{len(words)}I', *words)


KERNEL = expected_kernel()


def check_image(disassembly, rom):
    symbols = re.findall(r'^([0-9a-f]{8}) <(probe_cpu(?:_end)?)>:$', disassembly, re.M)
    if [name for _, name in symbols] != ['probe_cpu', 'probe_cpu_end']:
        raise ValueError('missing or duplicate CPU symbols')
    start, end = (int(addr, 16) for addr, _ in symbols)
    if start % 16 or not 0x80000400 <= start < end <= 0x8000F400 or end - start != len(KERNEL):
        raise ValueError('unexpected CPU kernel bounds')
    offset = 0x1000 + start - 0x80000400
    if rom[offset:offset + len(KERNEL)] != KERNEL:
        raise ValueError('CPU kernel machine words changed')
    return start


if __name__ == '__main__':
    addresses = set()
    for name in ('next_cpu', 'next_cpu-silent'):
        path = Path(__file__).resolve().parent / 'build' / name
        addresses.add(check_image(path.with_suffix('.dis').read_text(), path.with_suffix('.z64').read_bytes()))
    if len(addresses) != 1:
        raise ValueError('CPU kernels linked at different addresses')
    print(f'next_cpu pair: {len(KERNEL)//4} words checked at {addresses.pop():#x}')
