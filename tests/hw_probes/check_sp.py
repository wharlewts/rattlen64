#!/usr/bin/env python3
"""Check every linked SP probe instruction, including the embedded RSP program."""
from pathlib import Path
import re
import struct


def poll(code):
    # Codes 1..4 wait for DMA idle, 5..6 for HALT and 7 for MI_INTR_DP.
    load = 0x8D030018 if code <= 4 else 0x8D030010 if code <= 6 else 0x8D830008
    mask = 32 if code == 7 else 1
    branch = 0x10600006 if code <= 4 else 0x14600006
    return [0x34021000, load, 0x30630000 | mask, branch, 0x2442FFFF,
            0x1440FFFB, 0, 0x34030000 | code, 0x03E00008, 0xAC830000]


def read(row, load, mask=None):
    middle = [] if mask is None else [0x33180000 | mask]
    return [load, *middle, 0xAC980000 | (row * 4)]


def cause(row):
    return [0, 0, 0x40186800, 0, 0x33180400, 0xAC980000 | (row * 4)]


def dma():
    words = [0x3C08A404, 0x3C09A400, 0x3C0AA025, 0x3C0B0025, 0x3C0CA430,
             0x3C0DA408, 0x3C0EA410, 0x3C0F5350, 0x35EF3031, 0xAC8F0000,
             0x340F0555, 0xAD8F000C, 0x340F00AE, 0xAD0F0010, *poll(1)]
    sem = 0x8D18001C
    words += [0xAD00001C, *read(1, sem), *read(2, sem), 0xAD00001C,
              *read(3, sem), 0xAD00001C]
    words += [0x340F1357, 0xAD4F0000, 0x340F2468, 0xAD4F0004, 0x340F7777,
              0xAD4F0008, 0xAD4F000C, 0x340F369A, 0xAD4F0010, 0x340F48BC,
              0xAD4F0014, 0x340F0100, 0xAD0F0000, 0xAD0B0004, 0x3C190080,
              0x37391007, 0xAD190008, *poll(2)]
    for i in range(4):
        words += read(4+i, 0x8D380100 + 4*i)
    words += read(8, 0x8D980008, 1) + [0x340F7777]
    words += [0xAD4F0000 | offset for offset in range(60, 92, 4)]
    words += [0x340F0100, 0xAD0F0000, 0x356F0040, 0xAD0F0004, 0xAD19000C, *poll(3)]
    for i in range(8):
        words += read(9+i, 0x8D58003C + 4*i)
    return words + read(17, 0x8D980008, 1)


def rsp():
    # LW, NOP, ADDIU, SW, BREAK, NOP. Encode the CPU stores to RAM.
    program = (0x8C010100, 0, 0x24210007, 0xAC010110, 13, 0)
    words = []
    for offset, insn in enumerate(program):
        if insn >> 16:
            words += [0x3C0F0000 | (insn >> 16), 0x35EF0000 | (insn & 65535)]
        elif insn:
            words += [0x340F0000 | insn]
        words += [(0xAD4F0060 if insn else 0xAD400060) + 4*offset]
    words += [0x340F1000, 0xAD0F0000, 0x356F0060, 0xAD0F0004, 0x340F0017,
              0xAD0F0008, *poll(4)]
    for run, setup in enumerate(([0xAD200110], [0x340F2469, 0xAD2F0100])):
        words += [*setup, 0xADA00000, 0x340F0005 | (run << 8), 0xAD0F0010, *poll(5+run)]
        row = 18 + run*3
        words += read(row, 0x8D380110) + read(row+1, 0x8D180010, 0x43) + read(row+2, 0x8D980008, 1)
    return words


def interrupts():
    pending, mask = 0x8D980008, 0x8D98000C
    return [
        *cause(24), 0x340F0002, 0xAD8F000C, *read(25, mask), *cause(26),
        0x340F008C, 0xAD0F0010, *read(27, pending, 1), *cause(28), *read(29, 0x8D180010, 0x43),
        0x340F0010, 0xAD0F0010, *read(30, pending, 1), *cause(31),
        0x340F0001, 0xAD8F000C, *cause(32), *read(33, pending, 1),
        0x340F0800, 0xAD8F0000, 0xAD8F000C, 0x3C0FE900, 0xAD4F0080, 0xAD400084,
        0x340F0015, 0xADCF000C, 0x356F0080, 0xADCF0000, 0x356F0088, 0xADCF0004,
        *poll(7), *read(34, 0x8DD80008), *read(35, pending, 0x21), *read(36, mask), *cause(37),
        0x340F0800, 0xAD8F0000, *read(38, pending, 0x21), *cause(39),
        0x340F0008, 0xAD0F0010, *read(40, pending, 0x21),
        0x340F0400, 0xAD8F000C, *read(41, mask), 0x03E00008, 0,
    ]


KERNEL = struct.pack('>297I', *dma(), *rsp(), *interrupts())


def check_image(disassembly, rom):
    symbols = re.findall(r'^([0-9a-f]{8}) <(probe_sp(?:_end)?)>:$', disassembly, re.M)
    if [name for _, name in symbols] != ['probe_sp', 'probe_sp_end']:
        raise ValueError('missing or duplicate SP symbols')
    start, end = (int(address, 16) for address, _ in symbols)
    if start % 16 or not 0x80000400 <= start < end <= 0x8000F400 or end-start != len(KERNEL):
        raise ValueError('unexpected SP kernel bounds')
    offset = 0x1000 + start - 0x80000400
    if rom[offset:offset + len(KERNEL)] != KERNEL:
        raise ValueError('SP kernel machine words changed')
    return start


if __name__ == '__main__':
    addresses = set()
    for name in ('next_sp', 'next_sp-silent'):
        path = Path(__file__).resolve().parent / 'build' / name
        addresses.add(check_image(path.with_suffix('.dis').read_text(), path.with_suffix('.z64').read_bytes()))
    if len(addresses) != 1:
        raise ValueError('SP kernels linked at different addresses')
    print(f'next_sp pair: {len(KERNEL)//4} words checked at {addresses.pop():#x}')
