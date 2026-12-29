"""Verify dispatch, cache invalidation, gap placement and all linked trial words."""
from pathlib import Path
import re
import struct

from check_gap import BASE, trial
from phase import TRIALS, pcs

END = 0x800025B8


def dispatch():
    targets = (48, 44, 40, 48)
    invalidations = (range(0, 320, 32), (), (64,), (96,), (128,), (64, 96, 128))
    words = [0x03E03025, 0x24AE0028]
    for row in range(10):
        if row < 6:
            words.extend(0xBCB00000 + offset for offset in invalidations[row])
        else:
            words.append(0x24AE0000 + targets[row-6])
        words.extend([0xF, 0x00A0F809, 0, 0xAC820004 + 4*row])
    return words + [0x00C00008, 0x24840028]


def expected_kernel():
    words = [0x03E0C825, 0x3C08A404, 0x3C0CA430, 0x3C0F5048, 0x35EF5331, 0xAC8F0000]
    for address, _, _ in TRIALS:
        words.extend([0x3C058000, 0x34A50000 | (address & 0xFFFF), 0x0C000200, 0])
    words.extend([0x03200008, 0])
    words.extend([0] * ((0x80000800-BASE)//4 - len(words)))
    words.extend(dispatch())
    for address, gap, offset in sorted(TRIALS):
        start = (address - BASE) // 4
        if start < len(words):
            raise ValueError("overlapping phase trial")
        words.extend([0] * (start - len(words)))
        body = trial(gap, False, offset)
        body[8] = 0x01C00008  # jr t6, in place of one NOP before the first Cause read
        words.extend(body)
    for cid in range(1340, 1346):
        store, early = pcs(cid, 0)
        if words[(store-BASE)//4] != 0xAD8F000C or words[(early-BASE)//4] != 0x40186800:
            raise ValueError("phase PC mismatch")
    return struct.pack(f">{(END-BASE)//4}I", *words)


KERNEL = expected_kernel()


def check_image(disassembly, rom):
    symbols = re.findall(r"^([0-9a-f]{8}) <(probe_phase(?:_end)?)>:$", disassembly, re.M)
    if symbols != [(f"{BASE:08x}", "probe_phase"), (f"{END:08x}", "probe_phase_end")]:
        raise ValueError("missing, duplicate or relocated phase kernel")
    offset = 0x1000 + BASE - 0x80000400
    if rom[offset:offset+len(KERNEL)] != KERNEL:
        raise ValueError("phase kernel machine words changed")
    return BASE


if __name__ == "__main__":
    for name in ("next_phase", "next_phase-silent"):
        path = Path(__file__).resolve().parent / "build" / name
        check_image(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    print(f"next_phase pair: {len(KERNEL)//4} words checked at {BASE:#x}")
