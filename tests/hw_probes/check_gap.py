"""Verify dispatch, cache invalidation, gap placement and all linked trial words."""
from pathlib import Path
import re
import struct

from gap import GAPS, pcs

BASE = 0x80000690
END = 0x800038FC


def trial(gap, alu, offset):
    slots = [0x340E0001, 0x34030002] * 16 if alu else [0] * 32
    return [
        0x340F00AE, 0xAD0F0010, 0x340F0556, 0xAD8F000C, 0x8D98000C,
        0x340F0010, 0xAD0F0010, 0x8D980008, *([0] * (7 if offset == 8 else 12)),
        0x40096800, 0, 0x340F0001, 0xAD8F000C, *slots[:gap], 0x40186800, 0,
        0x8D8A0008, 0x8D8B000C, 0, 0, 0x400D6800, 0, 0x340F0008, 0xAD0F0010,
        0x33020400, 0x31290400, 0x00094842, 0x00491025, 0x31AD0400, 0x000D6840,
        0x004D1025, 0x314A0001, 0x004A1025, 0x316B003F, 0x000B5840, 0x03E00008,
        0x004B1025,
    ]


def expected_kernel():
    words = [0x03E0C825, 0x3C08A404, 0x3C0CA430, 0x3C0F4741,
             0x35EF5031, 0xAC8F0000, 0x3C058000, 0x34A51100]
    dispatch = [0xBCB00000 + i for i in range(0, 320, 32)]
    dispatch.extend([0xF, 0x00A0F809, 0, 0xAC820004, 0x00A0F809, 0,
                     0xAC820008, 0x24840008, 0x24A50140])
    words.extend(dispatch * 32)
    words.extend([0x03200008, 0])
    for i in range(32):
        start = (0x80001100 - BASE + 320*i) // 4
        if start < len(words):
            raise ValueError("overlapping gap trial")
        words.extend([0] * (start - len(words)))
        words.extend(trial(GAPS[i//4], i & 2, 28 if i & 1 else 8))
        store, sample = pcs(1180 + i//4, 2*(i % 4))
        if words[(store-BASE)//4] != 0xAD8F000C or words[(sample-BASE)//4] != 0x40186800:
            raise ValueError("gap PC mismatch")
    return struct.pack(f">{(END-BASE)//4}I", *words)


KERNEL = expected_kernel()


def check_image(disassembly, rom):
    symbols = re.findall(r"^([0-9a-f]{8}) <(probe_gap(?:_end)?)>:$", disassembly, re.M)
    if symbols != [(f"{BASE:08x}", "probe_gap"), (f"{END:08x}", "probe_gap_end")]:
        raise ValueError("missing, duplicate or relocated gap kernel")
    offset = 0x1000 + BASE - 0x80000400
    if rom[offset:offset+len(KERNEL)] != KERNEL:
        raise ValueError("gap kernel machine words changed")
    return BASE


if __name__ == "__main__":
    for name in ("next_gap", "next_gap-silent"):
        path = Path(__file__).resolve().parent / "build" / name
        check_image(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    print(f"next_gap pair: {len(KERNEL)//4} words checked at {BASE:#x}")
