#!/usr/bin/env python3
"""Pin both comparators, timeout branches and VI restoration word by word."""
from pathlib import Path
import re
import struct

BASE = 0x80000690
MI = 0x8d2f0008
CURRENT = 0x8d0f0010
COMPARE = 0x8d0f000c


def poll(stage, load, mask, value):
    # Branch displacement to the common restore block from stages 2..9.
    restore = (130, 116, 94, 79, 62, 39, 24, 7)[stage-2]
    return [0x34020000 | stage, 0x3c0e0004, load, 0x31ef0000 | mask,
            0x39f80000 | value, 0x13000005, 0x25ceffff, 0x15c0fffa,
            0, 0x10000000 | restore, 0]


def sample(load, mask, slot):
    return [load, 0x31ef0000 | mask, 0xac8f0000 + 4*slot]


def compare(target, ack, row, stage):
    out = 0xac8f0000 + 4*row
    return [
        0x340f0000 | target, 0xad0f000c,
        *sample(COMPARE, 1023, row), *sample(MI, 8, row+1),
        *poll(stage, MI, 8, 8), out+8, *sample(CURRENT, 1022, row+3),
        *poll(stage+1, CURRENT, 1022, target+4), out+16,
        *sample(MI, 8, row+5), 0x340f0000 | ack, 0xad0f0010,
        *poll(stage+2, MI, 8, 0), out+24, *sample(CURRENT, 1022, row+7),
    ]


KERNEL = struct.pack(
    ">183I", 0x3c08a440, 0x3c09a430, 0x8d0a0000, 0x8d0b000c, 0x8d0c0018, 0x8d0d001c,
    0x34190000, 0x11800003, 0x31af0fff, 0x15e00009, 0, 0x314f0003, 0x15e00095,
    0x34020001, 0x34190001, 0x340f0c15, 0xad0f001c, 0x340f020d, 0xad0f0018,
    0x340f03fe, 0xad0f000c, 0xad000010,
    *poll(2, MI, 8, 0), *sample(COMPARE, 1023, 1),
    *poll(3, CURRENT, 1022, 64), *sample(MI, 8, 2),
    *compare(80, 0, 3, 4), *compare(160, 1022, 11, 7),
    0x3c024c4e, 0x34423031, 0x13200003, 0, 0xad0c0018, 0xad0d001c, 0xad0b000c,
    0xad000010, 0xf, 0x8d0f0000, 0x01ea7826, 0xac8f004c, COMPARE, 0x01eb7826,
    0xac8f0050, 0x8d0f0018, 0x01ec7826, 0xac8f0054, 0x8d0f001c, 0x01ed7826,
    0xac8f0058, 0x03e00008, 0xac820000,
)


def check_image(disassembly, rom):
    symbols = re.findall(r"^([0-9a-f]{8}) <(probe_line(?:_end)?)>:$", disassembly, re.M)
    if symbols != [(f"{BASE:08x}", "probe_line"), (f"{BASE+len(KERNEL):08x}", "probe_line_end")]:
        raise ValueError("missing, duplicate or relocated VI line kernel")
    offset = 0x1000 + BASE - 0x80000400
    if rom[offset:offset+len(KERNEL)] != KERNEL:
        raise ValueError("VI line kernel machine words changed")
    return BASE


if __name__ == "__main__":
    for name in ("next_line", "next_line-silent"):
        path = Path(__file__).resolve().parent / "build" / name
        check_image(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    print(f"next_line pair: {len(KERNEL)//4} words checked at {BASE:#x}")
