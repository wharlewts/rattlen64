#!/usr/bin/env python3
"""Validate every linked VI/DP word in both emulator images."""
from pathlib import Path
import re


# Control word, VI snapshot, paired aliases, cache invalidations, data stores.
SETUP = """
3c085649 35083031 ac880000 3c08a440 8d0d0000 8d0e0004 8d0f0008
3c05a024 3c06a034 3c188024 3c198034 bf110000 bf310010 0000000f
34091357 340a2468 aca90000 acca0010 0000000f
"""
# Blank and active readback, same and split banks, then change VI origin.
ACTIVE = """
3409320c 3c0a0024 340b0140 ad090000 ad0a0004 ad0b0008 0000000f
8d090000 8d0a0004 8d0b0008 ac890004 ac8a0008 ac8b000c
3409320e ad090000 0000000f
8d090000 8d0a0004 8d0b0008 ac890010 ac8a0014 ac8b0018
8ca90000 8cca0010 8f0b0000 8f2c0010 ac89001c ac8a0020 ac8b0024 ac8c0028
3c090034 35290010 ad090004 0000000f 8d090004 8caa0000 8ccb0010
ac89002c ac8a0030 ac8b0034
"""
# Blank again, check stale aliases, invalidate and check both refills.
BLANK = """
3409320c 3c0a0024 ad090000 ad0a0004 0000000f
8d090000 8d0a0004 8d0b0008 ac890038 ac8a003c ac8b0040
3409369a 340a48cd aca90000 acca0010 0000000f
8ca90000 8cca0010 8f0b0000 8f2c0010 ac890044 ac8a0048 ac8b004c ac8c0050
bf110000 bf310010 0000000f 8f090000 8f2a0010 ac890054 ac8a0058
"""
# Restore VI triplet, XOR, set and clear DP freeze, return with NOP slot.
RESTORE = """
ad0e0004 ad0f0008 ad0d0000 0000000f 8d090000 8d0a0004 8d0b0008
012d4826 014e5026 016f5826 ac89005c ac8a0060 ac8b0064
3c08a410 34090008 ad09000c 0000000f 8d0a000c 34090004 ad09000c
0000000f 8d0b000c 314a0002 316b0002 ac8a0068 ac8b006c 03e00008 00000000
"""
KERNEL = bytes.fromhex(SETUP + ACTIVE + BLANK + RESTORE)


def check_image(disassembly, rom):
    symbols = re.findall(r'^([0-9a-f]{8}) <(probe_vi(?:_end)?)>:$', disassembly, re.M)
    if [name for _, name in symbols] != ['probe_vi', 'probe_vi_end']:
        raise ValueError('missing or duplicate VI kernel symbol')
    start, end = (int(addr, 16) for addr, _ in symbols)
    if start % 16 or not 0x80000400 <= start < end <= 0x8000f400 or end-start != len(KERNEL):
        raise ValueError('unexpected VI kernel bounds')
    offset = 0x1000 + start - 0x80000400
    if rom[offset:offset+len(KERNEL)] != KERNEL:
        raise ValueError('VI kernel machine words changed')
    return start


if __name__ == '__main__':
    addresses = set()
    for name in ('next_vi', 'next_vi-silent'):
        path = Path(__file__).resolve().parent / 'build' / name
        addresses.add(check_image(path.with_suffix('.dis').read_text(), path.with_suffix('.z64').read_bytes()))
    if len(addresses) != 1:
        raise ValueError('VI kernels linked at different addresses')
    print(f'next_vi pair verified all {len(KERNEL)//4} words at {addresses.pop():#x}')
