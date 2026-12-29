"""Pin each interrupt source, all bounded gaps, the vector and its handler."""
from pathlib import Path
import re
import struct

from check_pi import check_sentinel

BASE = 0x80000690
PUBLISH = [0xBD390180, 15, 0xBD300180, 0, 0, 0]
DELIVER = 0x0C0002B6


def prepare(index, src, enable, reg, ack):
    return [0x2444000C + 96*index, 0x34050000 | src, 0x340E0000 | enable,
            0x3C060000 | (reg >> 16), 0x34C60000 | (reg & 0xffff), 0x34070000 | ack,
            0xACC70000, 0x8D090008, 0x01254824, 0xAC890000]


def poll(timeout):
    return [0x3C0B0008, 0x8D090008, 0x01254824, 0x15200005, 0x256BFFFF,
            0x1560FFFB, 0, 0x10000000 | timeout, 0, 0xAC890004]


def vi(index, line, timeout):
    return [0x3C0AA440, 0x340903FF, 0xAD49000C, *prepare(index, 8, 0x80, 0xA4400010, 0),
            0x34090000 | line, 0xAD49000C, *poll(timeout), 0x8D490010,
            0x312903FE, DELIVER, 0xAC890008]


def status(bits):
    return [0x3C093400, 0x35290000 | bits, 0x40896000]


def blocked(bits, offset):
    return [*status(bits), *([0]*64), 0x40096000, 0x400A6800, 0x8C8B0030, 0x31290407,
            0x000B5C00, 0x012B4825, 0xAC890000 | offset, 0x314A0400,
            0xAC8A0004 + offset, *status(0), 0, 0, 0, 0]


KERNEL = struct.pack(
    '>762I',
    0x27BDFFF0, 0xAFBF0000, 0x00801025, 0x3C08A430, 0x34090555, 0xAD09000C,
    0x3C094952, 0x35295131, 0xAC490000, 0x3C09A440, 0x8D2F000C, 0x8D380018,
    0x8D39001C, 0x8D230020, 0x3C098000, 0x8D2C0180, 0x8D2D0184, 0x3C0A8000,
    0x254A1170, 0x8D4B0000, 0xAD2B0180, 0xAD200184, *PUBLISH,
    # PI idle check and 16-byte cart read.
    0x34050010, 0x3C0AA460, 0x340B1000, 0x8D490010, 0x31290007, 0x11200005,
    0x256BFFFF, 0x1560FFFB, 0, 0x100000C8, 0, *prepare(0, 16, 0x200, 0xA4600010, 2),
    0x3C09A027, 0xAD200000, 15, 0x3C090027, 0xAD490000, 0x3C091001, 0xAD490004,
    0x3409000F, 0xAD49000C, *poll(0xAC), 0x8D490010, 0x31290007, 0x152000A7, 0,
    0x3C09A027, 0x8D290000, DELIVER, 0xAC890008,
    # DP SyncFull.
    *prepare(1, 32, 0x800, 0xA4300000, 0x800), 0x3C0AA025, 0x3C09E900,
    0xAD490000, 0xAD400004, 15, 0x3C0AA410, 0x34090015, 0xAD49000C, 0x3C090025,
    0xAD490000, 0x25290008, 0xAD490004, *poll(0x84), 0x8D490008, DELIVER, 0xAC890008,
    # AI silence and drain.
    0x3C0AA450, 0xAD400008, *prepare(2, 4, 0x20, 0xA450000C, 0), 0x8D49000C,
    0x00094F82, 0x15200070, 0, 0x3C09A02A, 0x340B0080, 0xAD200000, 0x256BFFFF,
    0x1560FFFD, 0x25290004, 15, 0x340905EF, 0xAD490010, 0x3409000F, 0xAD490014,
    0x34090001, 0xAD490008, 0x3C09002A, 0x340B0100, 0xAD490000, 0xAD4B0004,
    0x25290100, 0xAD490000, 0xAD4B0004, 0xAD40000C, 0x3C0B0002, 0x8D49000C,
    0x00094F82, 0x11200005, 0x256BFFFF, 0x1560FFFB, 0, 0x10000052, 0, 0xAC890008,
    *poll(0x48), DELIVER, 0xAD400008,
    # VI, timeout handling and restoration.
    0x3C0AA440, 0x3C090C15, 0x35290C15, 0xAD490020, 0x34090C15, 0xAD49001C,
    0x3409020D, 0xAD490018, *vi(3, 64, 0x25), *vi(4, 320, 8), 0x1000000A, 0,
    0xAC450000, 0x3C09A450, 0xAD200008, 0x34090010, 0x14A90004, 0, 0x3C09A460,
    0x340A0003, 0xAD2A0010, 0x3C09A440, 0xAD230020, 0xAD39001C, 0xAD380018,
    0xAD2F000C, 0xAD200010, 0x3C098000, 0xAD2C0180, 0xAD2D0184, *PUBLISH,
    0x3C09A000, 0x8D2A0180, 0x018A6026, 0x8D2A0184, 0x01AA6826, 0x018D6025,
    0xAC4C0004, 0x40096000, 0x8FBF0000, 0xAC490008, 0x03E00008, 0x27BD0010,
    # Delivery windows, entry predicate and acknowledgement readback.
    0x8D09000C, 0xAC89000C, *blocked(0x401, 16), 0xAD0E000C, *blocked(1, 24),
    *blocked(0x400, 32), 0x8D090008, 0x01254824, 0xAC890028, 0x8D09000C,
    0xAC89002C, 0x3C0A8000, 0x254A0EF8, 0x3C0B8000, 0x256B10F8, *status(0x401),
    *([0]*129), 0x40096000, 0, 0x31290407, 0xAC890048, *status(0), 0, 0, 0, 0,
    0x8D090008, 0x01254824, 0xAC89004C, 0x40096800, 0, 0x31290400, 0xAC890050,
    0x8D09000C, 0xAC890054, 0x34090555, 0xAD09000C, 0xACC70000, 0x8D09000C,
    0xAC890058, 0x40096000, 0, 0x03E00008, 0xAC89005C,
    # Handler and duplicate guard.
    0x0800045E, 0, 0x8C9A0030, 0x275A0001, 0xAC9A0030, 0x275AFFFF,
    0x1740002D, 0, 0x401B6800, 0x3C1A8000, 0x375A047C, 0x037AD824, 0xAC9B0034,
    0x337B007C, 0x17600025, 0, 0x401A6000, 0, 0x335A0407, 0xAC9A0038, 0x401A7000,
    0, 0x034AD82B, 0x017AD02B, 0x037AD825, 0x3B7B0001, 0xAC9B003C, 0x8D1A0008,
    0x0345D024, 0xAC9A0040, 0x8D1A000C, 0xAC9A0044, 0xACC70000, 0x8D1A0008,
    *([0]*16), 0x42000018, 0, 0x3C1A3400, 0x375A0002, 0x409A6000, 0, 0,
    0x3C1A8000, 0x275A10FC, 0x409A7000, 0, 0, 0, 0, 0x42000018, 0,
)


def check_image(disassembly, rom):
    symbols = re.findall(r'^([0-9a-f]{8}) <(probe_irq(?:_end)?)>:$', disassembly, re.M)
    if symbols != [(f'{BASE:08x}', 'probe_irq'), (f'{BASE+len(KERNEL):08x}', 'probe_irq_end')]:
        raise ValueError("missing, duplicate or relocated IRQ kernel")
    offset = 0x1000 + BASE - 0x80000400
    if rom[offset:offset+len(KERNEL)] != KERNEL:
        raise ValueError("IRQ kernel machine words changed")
    if any(rom[:0x1000]) or len(rom) >= 0x10000:
        check_sentinel(rom)
    return BASE


if __name__ == "__main__":
    for name in ("next_irq", "next_irq-silent"):
        path = Path(__file__).resolve().parent / "build" / name
        rom = path.with_suffix(".z64").read_bytes()
        check_image(path.with_suffix(".dis").read_text(), rom)
        check_sentinel(rom)
    print(f"next_irq pair: {len(KERNEL)//4} words checked at {BASE:#x}, 16 source bytes")
