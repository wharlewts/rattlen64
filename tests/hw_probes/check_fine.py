"""Verify dispatch, cache invalidation, gap placement and all linked trial words."""
from pathlib import Path
import re
import struct

from check_gap import BASE, trial
from fine import GAPS, pcs

END = 0x8000313C


def expected_kernel():
    words = [0x03E0C825, 0x3C08A404, 0x3C0CA430, 0x3C0F4649,
             0x35EF4E31, 0xAC8F0000, 0x3C058000, 0x34A51100]
    dispatch = [0xBCB00000 + i for i in range(0, 320, 32)]
    dispatch.extend([0xF, 0x00A0F809, 0, 0xAC820004, 0x00A0F809, 0,
                     0xAC820008, 0x00A0F809, 0, 0xAC82000C, 0x2484000C, 0x24A50140])
    words.extend(dispatch * 26)
    words.extend([0x03200008, 0])
    for i in range(26):
        start = (0x80001100 - BASE + 320*i) // 4
        if start < len(words):
            raise ValueError("overlapping gap trial")
        words.extend([0] * (start - len(words)))
        words.extend(trial(GAPS[i//2], False, 28 if i & 1 else 8))
        store, sample = pcs(1300 + i//2, 3*(i % 2))
        if words[(store-BASE)//4] != 0xAD8F000C or words[(sample-BASE)//4] != 0x40186800:
            raise ValueError("gap PC mismatch")
    return struct.pack(f">{(END-BASE)//4}I", *words)


KERNEL = expected_kernel()


def check_image(disassembly, rom):
    symbols = re.findall(r"^([0-9a-f]{8}) <(probe_fine(?:_end)?)>:$", disassembly, re.M)
    if symbols != [(f"{BASE:08x}", "probe_fine"), (f"{END:08x}", "probe_fine_end")]:
        raise ValueError("missing, duplicate or relocated fine kernel")
    offset = 0x1000 + BASE - 0x80000400
    if rom[offset:offset+len(KERNEL)] != KERNEL:
        raise ValueError("fine kernel machine words changed")
    return BASE


if __name__ == "__main__":
    for name in ("next_fine", "next_fine-silent"):
        path = Path(__file__).resolve().parent / "build" / name
        check_image(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    print(f"next_fine pair: {len(KERNEL)//4} words checked at {BASE:#x}")
