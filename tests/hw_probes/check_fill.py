#!/usr/bin/env python3
"""Pin all linked DP probe instructions, including command construction."""
from pathlib import Path
import re
import struct

BASE = 0x80000690


def poll(load, mask, want, stage):
    return [0x340e1000, load, 0x31ef0000 | mask, 0x39f80000 | want,
            0x13000006, 0x25ceffff, 0x15c0fffa, 0, 0x34020000 | stage,
            0x03e00008, 0xac820000]


def status(row):
    return [0x8d0f000c, 0x31ef0007, 0xac8f0000 + 4*row]


def commands(xbus, wide):
    def point(x, y):
        return x << 14 | y << 2

    src, other = (0xa400, 0xa028) if xbus else (0xa028, 0xa400)
    yield from [0x3c0b0000 | src, 0x3c0c0000 | other, 0x356b0800, 0x358c0800]
    yield from (0xad800000 + 4*i for i in (*range(12), 13))
    yield from [0x3c0de900, 0xad8d0030]
    data = [
        0xe7000000, 0, 0xef300000, 0, 0xff000007 | ((2+wide) << 19), 0x282000,
        0xed000000 | point(0 if wide else 4, 1), point(8, 4 if wide else 3),
        0xf7000000, 0x12ab34ff if wide else 0xf80107c1,
        0xf6000000 | (point(3, 2) if wide else point(7, 3)), 0, 0xe9000000, 0,
    ]
    for i, word in enumerate(data):
        if word:
            yield from [0x3c0d0000 | word >> 16, 0x35ad0000 | (word & 0xffff), 0xad6d0000 + 4*i]
        else:
            yield 0xad600000 + 4*i


def trial(xbus, wide, row, stage):
    yield from commands(xbus, wide)
    size = 32 if wide else 16
    for i in range(size):
        yield from [0x340d6000 + i, 0xad4d0000 + 4*i]
    out = 0xac8f0000 + 4*row
    yield from [
        0xf, *poll(0x8d2f0008, 32, 0, stage), out,
        0x340d0019 + xbus, 0xad0d000c, 0x3c0d0028, 0x35ad0800,
        0xad0d0000, 0x35ad0038, 0xad0d0004, *status(row+1),
        0x8d2f0008, 0x31ef0020, out+8, 0x340d0004, 0xad0d000c,
        *poll(0x8d2f0008, 32, 32, stage+1), out+12, *status(row+4),
        0xad390000, *poll(0x8d2f0008, 32, 0, stage+2), out+20,
    ]
    for i in range(size):
        yield from [0x8d4d0000 + 4*i, 0xac8d0000 + 4*(row+6+i)]


KERNEL = struct.pack(
    ">863I", 0x3c08a410, 0x3c09a430, 0x3c0aa028, 0x354a2000, 0x3c0ba404,
    *poll(0x8d6f0010, 13, 1, 1), *poll(0x8d0f000c, 0x770, 0, 2), 0x34190800, 0xad390000,
    *trial(0, 0, 1, 3), *trial(0, 1, 23, 6), *trial(1, 0, 61, 9), *trial(1, 1, 83, 12),
    0x340d0021, 0xad0d000c, *status(121), 0x340d0015, 0xad0d000c, *status(122),
    0x3c02464c, 0x34423031, 0x03e00008, 0xac820000,
)


def check_image(disassembly, rom):
    symbols = re.findall(r"^([0-9a-f]{8}) <(probe_fill(?:_end)?)>:$", disassembly, re.M)
    if symbols != [(f"{BASE:08x}", "probe_fill"), (f"{BASE+len(KERNEL):08x}", "probe_fill_end")]:
        raise ValueError("missing, duplicate or relocated fill kernel")
    offset = 0x1000 + BASE - 0x80000400
    if rom[offset:offset+len(KERNEL)] != KERNEL:
        raise ValueError("fill kernel machine words changed")
    return BASE


if __name__ == "__main__":
    for name in ("next_fill", "next_fill-silent"):
        path = Path(__file__).resolve().parent / "build" / name
        check_image(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    print(f"next_fill pair: {len(KERNEL)//4} words checked at {BASE:#x}")
