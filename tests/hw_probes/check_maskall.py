"""Pin all raw rows, the sparse command counters and both readback checks."""
from pathlib import Path
import re
import struct

BASE = 0x80000690
READBACK = [0xAD0A000C, 0x8D18000C, 0xAD03000C, 0x8D19000C,
            0x8D02000C, 0x3318003F, 0x3339003F, 0x3042003F]
PACK = [0x00031C80, 0x0018C300, 0x0019C980, 0x00781825, 0x00591025]


def captures(force):
    both = (3, 12, 48, 192, 768, 3072)
    commands = [0x555, 0xAAA, 0xFFF, *both, *(pair | (4095-force) for pair in both)]
    return [0x340A0000 | force, *(word for cmd in commands for word in (0x0C000281, 0x34030000 | cmd))]


KERNEL = struct.pack(
    ">238I",
    # Clear IE and pin both 0/1 and mixed preconditions.
    0x27BDFFE0, 0xAFBF0000, 0xAFB00004, 0xAFB10008, 0xAFB2000C, 0xAFB30010,
    0x3C08A430, 0x3C093400, 0x40896000, 0, 0, 0, 0, 0x40096000, 0x24850010, 0xAC890004,
    *captures(0x555), *captures(0xAAA), *captures(0x666), *captures(0x999),
    # Initialize aggregate, per-state and per-command counters.
    0x00009825, 0x00004825, 0x00005825, 0x256A0555, 0x00008025, 0x00008825,
    0x00009025, 0x00006025, 0x00007025, 0x00006825, 0x00007825, 0x01CF1825,
    *READBACK,
    # Compare against preserve-on-conflict, retain the first failing tuple.
    0x018D3026, 0x012D3826, 0x00C73024, 0x00C93026, 0x03093826, 0x00D93026,
    0x00C73025, 0x03223826, 0x00C73025, 0x26100001, 0x10C0000B, 0x02398821,
    0x16400009, 0x26730001, *PACK, 0x00629025, 0x3C068000, 0x02469025,
    # Advance odd and even command bits, then the initial state.
    0x25EFF556, 0x31EF0AAA, 0x25AD0001, 0x2DA60040, 0x14C0FFDC, 0,
    0x25CEFAAB, 0x31CE0555, 0x258C0001, 0x2D860040, 0x14C0FFD4, 0,
    0x16400002, 0x00108480, 0x02119025, 0xACB20000, 0x256BFAAB, 0x316B0555,
    0x25290001, 0x2D260040, 0x14C0FFC4, 0x24A50004,
    # Restore all masks to zero. Return the control words and raw subroutine.
    0x340A0555, 0xAD0A000C, 0x8D0A000C, 0x314A003F, 0x3C0B4D41, 0x016A5825,
    0xAC8B0000, 0xAC93000C, 0x40096000, 0x8FBF0000, 0xAC890008, 0x8FB00004,
    0x8FB10008, 0x8FB2000C, 0x8FB30010, 0x03E00008, 0x27BD0020,
    *READBACK, *PACK, 0x00621025, 0xACA20000, 0x03E00008, 0x24A50004,
)


def check_image(disassembly, rom):
    symbols = re.findall(r'^([0-9a-f]{8}) <(probe_maskall(?:_end)?)>:$', disassembly, re.M)
    if symbols != [(f'{BASE:08x}', 'probe_maskall'), (f'{BASE+len(KERNEL):08x}', 'probe_maskall_end')]:
        raise ValueError("missing, duplicate or relocated maskall kernel")
    offset = 0x1000 + BASE - 0x80000400
    if rom[offset:offset+len(KERNEL)] != KERNEL:
        raise ValueError("maskall kernel machine words changed")
    return BASE


if __name__ == "__main__":
    for name in ("next_maskall", "next_maskall-silent"):
        path = Path(__file__).resolve().parent / "build" / name
        check_image(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    print(f"next_maskall pair: {len(KERNEL)//4} words checked at {BASE:#x}")
