#!/usr/bin/env python3
"""Pin execution order, DMA bounds, FIFO variants and late samples."""
from pathlib import Path
import re
import struct

BASE = 0x80000690


def wait(stage, row, full=False):
    return [0x3c0d0004, 0x8d0b000c, 0x016f7024 if full else 0x016c7024,
            0x11c00008, 0x25adffff, 0x15a0fffb, 0, 0xad000008, 0xad00000c,
            0x34020000 | stage, 0x03e00008, 0xac820000, 0x016c5824, 0xac8b0000 + 4*row]


def irq(row):
    return [0x8d2b0008, 0x316b0004, 0xac8b0000 + 4*row]


def status(row):
    return [0x8d0b000c, 0x016c5824, 0xac8b0000 + 4*row]


def submit(slot, size):
    if not size:
        return [0]*4
    return [0x354b0000 + slot*1024, 0xad0b0000, 0x340b0000 + size, 0xad0b0004]


def trial(index, second, third):
    row = 3 + 16*index
    stage = 2 + 2*index
    return [
        0x340b0001, 0xad0b0008, *submit(0, 256), *status(row), *irq(row+1),
        *submit(1, second), *status(row+2), *submit(2, third), *status(row+3),
        0xad00000c, *irq(row+4), *wait(stage, row+5, True),
        0x8d0b0004, 0x2d6e0081, 0x39ce0001, 0xac8e0000 + 4*(row+6),
        0x000b702b, 0xac8e0000 + 4*(row+7),
        *irq(row+8), 0xad00000c, *irq(row+9),
        *wait(stage+1, row+10), *irq(row+11),
        0x340d1000, 0x8d0b000c, 0x25adffff, 0x15a0fffd, 0,
        *irq(row+12), *status(row+13), 0xad00000c, *irq(row+14),
        0xad000008, *status(row+15),
    ]


KERNEL = struct.pack(
    ">693I", 0x3c08a450, 0x3c09a430, 0x3c0cc000, 0x358c0001, 0x3c0f8000, 0x35ef0001,
    0x3c0aa02a, 0x340d0300, 0xad400000, 0x25adffff, 0x15a0fffd, 0x254a0004,
    0xf, 0x3c0a002a, 0xad000008, 0xad00000c, *wait(1, 1), *irq(2),
    0x340b05ef, 0xad0b0010, 0x340b000f, 0xad0b0014, *trial(0, 0, 0),
    *trial(1, 64, 0), *trial(2, 64, 64), *trial(3, 64, 1024),
    *trial(4, 1024, 0), *trial(5, 1024, 64), *trial(6, 1024, 1024),
    0xf, 0x3c025155, 0x34423031, 0x03e00008, 0xac820000,
)


def check_image(disassembly, rom):
    symbols = re.findall(r"^([0-9a-f]{8}) <(probe_queue(?:_end)?)>:$", disassembly, re.M)
    if symbols != [(f"{BASE:08x}", "probe_queue"), (f"{BASE+len(KERNEL):08x}", "probe_queue_end")]:
        raise ValueError("missing, duplicate or relocated AI queue kernel")
    offset = 0x1000 + BASE - 0x80000400
    if rom[offset:offset+len(KERNEL)] != KERNEL:
        raise ValueError("AI queue kernel machine words changed")
    return BASE


if __name__ == "__main__":
    for name in ("next_queue", "next_queue-silent"):
        path = Path(__file__).resolve().parent / "build" / name
        check_image(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    print(f"next_queue pair: {len(KERNEL)//4} words checked at {BASE:#x}")
