#!/usr/bin/env python3
"""Check every word of the linked next_fp kernels in both big-endian ROMs."""
from pathlib import Path
import re
import struct


def expected_kernel():
    words = []
    outputs = 0

    def store(reg=8):
        nonlocal outputs
        words.append(0xAC800000 | (reg << 16) | (outputs * 4))  # sw reg,offset(a0)
        outputs += 1

    def sample(read):
        words.extend([read, 0])
        store()

    result, csr = 0x44083000, 0x4448F800  # MFC1 f6 and CFC1 FCSR
    sample(0x44480000)
    words.extend([0x44C0F800, 0x3C083FC0, 0x44881000, 0x3C084000, 0x44882000,
                  0x3C084080, 0x44884000, 0x2408FFF9, 0x44885000, 0x44807000,
                  0x3C088000, 0x44888000, 0x3C084020, 0x44889000])
    for op in (0x46041180, 0x46041181, 0x46041182, 0x46041183, 0x46004184):
        words.append(op)
        sample(result)
    sample(csr)
    words.append(0x468051A0)
    sample(result)
    for op, back in ((0x46805321, 0x462061A4), (0x46001321, 0x462061A0)):
        words.extend([op, 0x44286000, 0, 0x0008483E])  # DMFC1 and DSRL32
        store(9)
        if op == 0x46805321:
            store()
        words.append(back)
        sample(result)
    for op in (0x4604103C, 0x4602203E, 0x46107032, 0x460E803C):
        words.append(op)
        sample(csr)
    for op in (0x46007187, 0x46008185, 0x46048182, 0x46048183, 0x46008186):
        words.append(op)
        sample(result)
    for mode in range(4):
        words.extend([0x34080000 | mode, 0x44C8F800, 0, 0, 0x460091A4])
        sample(result)
        sample(csr)
    words.extend([0x44C0F800, 0, 0, 0x460E2183])
    sample(result)
    sample(csr)
    words.append(0x46041180)
    sample(csr)
    words.extend([0x44C0F800, 0, 0])
    sample(csr)
    words.extend([0x40086000, 0, 0x3108FF01])
    store()
    words.extend([0x3C087000, 0x35081234, 0x40885800, 0, 0, 0, 0x40085800, 0x40096800])
    store()
    words.append(0x31298000)
    store(9)
    words.append(0x34080300)
    for cause in (0x40886800, 0x40806800):
        words.extend([cause, 0, 0, 0, 0x40096800, 0, 0x31290300])
        store(9)
    words.extend([0x03E00008, 0])
    return struct.pack(f'>{len(words)}I', *words)


KERNEL = expected_kernel()

def check_image(disassembly, rom):
    symbols = re.findall(r'^([0-9a-f]{8}) <(probe_fp(?:_end)?)>:$', disassembly, re.M)
    if [name for _, name in symbols] != ['probe_fp', 'probe_fp_end']:
        raise ValueError('missing or duplicate COP1 symbols')
    start, end = (int(addr, 16) for addr, _ in symbols)
    if start % 16 or not 0x80000400 <= start < end <= 0x8000F400 or end - start != len(KERNEL):
        raise ValueError('unexpected COP1 kernel bounds')
    offset = 0x1000 + start - 0x80000400
    if rom[offset:offset + len(KERNEL)] != KERNEL:
        raise ValueError('COP1 kernel machine words changed')
    return start


if __name__ == '__main__':
    addresses = set()
    for name in ('next_fp', 'next_fp-silent'):
        path = Path(__file__).resolve().parent / 'build' / name
        addresses.add(check_image(path.with_suffix('.dis').read_text(), path.with_suffix('.z64').read_bytes()))
    if len(addresses) != 1:
        raise ValueError('COP1 kernels linked at different addresses')
    print(f'next_fp pair: {len(KERNEL)//4} words checked at {addresses.pop():#x}')
