#!/usr/bin/env python3
"""Pin the complete linked next_rspvu kernel, RSP IMEM microcode, and DMEM seed."""
from pathlib import Path
import re
import struct
import sys

import rspvu

BASE = 0x80000690
IMEM_COUNT_ADDR = 0x800007e0
IMEM_WORDS_ADDR = 0x800007e4
DMEM_SEED_ADDR = 0x80000e00

KERNEL = bytes.fromhex("""
3c08a404 3c09a400 3c0aa408 3c0b5253 356b5056 ac8b0000 340b00ae ad0b0010 34021000 8d030018 10600006 2442ffff
1440fffc 00000000 340b0001 03e00008 ac8b0000 352c0400 340d0080 ad800000 258c0004 25adffff 15a0fffc 00000000
3c0c8000 258c0e00 8d8d0000 8d8e0004 258c0008 11c0000b 00000000 012d7825 8d980000 adf80000 258c0004 25ef0004
25ceffff 15c0fffa 00000000 080001be 00000000 3c0c8000 258c07e0 8d8e0000 3c0c8000 258c07e4 352f1000 8d980000
adf80000 258c0004 25ef0004 25ceffff 15c0fffa 00000000 ad400000 340b0005 ad0b0010 3402ffff 8d030010 30780001
17000006 2442ffff 1440fffb 00000000 340b0002 03e00008 ac8b0000 30630043 ac830004 352c0400 248d0008 340e007c
8d980000 adb80000 258c0004 25ad0004 25ceffff 15c0fffa 00000000 03e00008 00000000
""")

IMEM_BYTES = struct.pack(f">{len(rspvu.UCODE_WORDS)}I", *rspvu.UCODE_WORDS)

DMEM_SEED = bytes.fromhex("""
00000000 00000008 a0a1a2a3 a4a5a6a7 a8a9aaab acadaeaf b0b1b2b3 b4b5b6b7 b8b9babb bcbdbebf 00000100 00000060
80008000 7fffffff 40000001 c0000000 80007fff 7fffffff 40000001 20008000 7fff8000 ffff0000 12348000 0005fffb
0001ffff 00010000 12347fff 00050005 0005fffb 0010fff0 80007fff 0000fffe 00050005 00080008 80008000 00000002
00008000 00014000 ffff1234 00040002 10111213 14151617 18191a1b 1c1d1e1f 20212223 24252627 28292a2b 2c2d2e2f
01000200 03000400 05000600 07000800 8000ffff 00000001 7ffffffe 80010000 80008000 12348000 7fff1234 7fff8000
00000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000
00000000 00000000 00000000 00000000 00000001 00020003 00040005 00060007 01000101 01020103 01040105 01060107
02000201 02020203 02040205 02060207 03000301 03020303 03040305 03060307 04000401 04020403 04040405 04060407
05000501 05020503 05040505 05060507 06000601 06020603 06040605 06060607 07000701 07020703 07040705 07060707
00000fe0 00000008 d0d1d2d3 d4d5d6d7 d8d9dadb dcdddedf e0e1e2e3 e4e5e6e7 e8e9eaeb ecedeeef ffffffff 00000000
""")


def check_image(disassembly, rom):
    symbols = re.findall(r"^([0-9a-f]{8}) <(probe_rspvu(?:_end)?)>:$", disassembly, re.M)
    if symbols != [(f"{BASE:08x}", "probe_rspvu"), (f"{BASE + len(KERNEL):08x}", "probe_rspvu_end")]:
        raise ValueError("missing, duplicate or relocated rspvu kernel")
    offset = 0x1000 + BASE - 0x80000400
    if rom[offset:offset + len(KERNEL)] != KERNEL:
        raise ValueError("rspvu kernel machine words changed")
    extra = re.findall(r"^([0-9a-f]{8}) <(rspvu_(?:imem_count|imem_words|dmem_seed))>:$", disassembly, re.M)
    if extra or re.search(r"^[0-9a-f]{8}:\t", disassembly, re.M):
        if extra != [
            (f"{IMEM_COUNT_ADDR:08x}", "rspvu_imem_count"),
            (f"{IMEM_WORDS_ADDR:08x}", "rspvu_imem_words"),
            (f"{DMEM_SEED_ADDR:08x}", "rspvu_dmem_seed"),
        ]:
            raise ValueError("missing, duplicate or relocated rspvu microcode/seed tables")
        cnt_off = 0x1000 + IMEM_COUNT_ADDR - 0x80000400
        if struct.unpack_from(">I", rom, cnt_off)[0] != len(rspvu.UCODE_WORDS):
            raise ValueError("rspvu_imem_count mismatch")
        imem_off = 0x1000 + IMEM_WORDS_ADDR - 0x80000400
        if rom[imem_off:imem_off + len(IMEM_BYTES)] != IMEM_BYTES:
            raise ValueError("embedded RSP microcode words differ from rspvu.UCODE_WORDS")
        seed_off = 0x1000 + DMEM_SEED_ADDR - 0x80000400
        if rom[seed_off:seed_off + len(DMEM_SEED)] != DMEM_SEED:
            raise ValueError("embedded RSP DMEM seed words changed")
    return BASE


if __name__ == "__main__":
    build_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "build"
    for profile in ("next_rspvu", "next_rspvu-silent"):
        path = build_dir / profile
        check_image(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    print(
        f"next_rspvu pair: {len(KERNEL)//4} MIPS words + "
        f"{len(rspvu.UCODE_WORDS)} RSP IMEM words checked at {BASE:#x}"
    )
