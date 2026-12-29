"""Pin all source transitions, exception windows and return paths."""
from pathlib import Path
import re
import struct

BASE = 0x80000690
PUBLISH = [0xBD590180, 15, 0xBD500180, 0, 0, 0]
ACK_SP = [0x341A0008, 0xAD3A0010]
ACK_DP = [0x341A0800, 0xAD1A0000]
RAISE = [0x341A0010, 0xAD3A0010]
DISARM = [0x341A0555, 0xAD1A000C, *ACK_SP, *ACK_DP]
PENDING = [0x8D1A0008, 0x335A0021]


def sample(index):
    return [*PENDING, 0xAC9A0000 + 4*index, *([0]*16), 0x401A6800,
            0, 0x335A0400, 0xAC9A0004 + 4*index]


def entry(index, lo_reg, fail):
    out = 0xAC800000 + 4*index
    return [0x401B6800, 0x3C1A8000, 0x375A047C, 0x037AD824, out | 0x1B0000,
            0x337B007C, 0x17600000 | fail, 0, 0x401A6000, 0, 0x335A0407,
            out + 0x1A0004, 0x401A7000, 0, 0x0340D023 | lo_reg << 16,
            0x2F5A0204, out + 0x1A0008, *PENDING, out + 0x1A000C]


def resume(reg):
    return [0x40807000 | reg << 16, 0, 0, 0, 0, 0x42000018, 0]


KERNEL = struct.pack(
    ">767I",
    # Vector, saved registers, command and permitted EPC windows.
    0x00801025, 0x3C08A430, 0x3C09A404, 0x3C0A4D55, 0x354A4C31,
    0xAC4A0000, 0x3C0A8000, 0x8D4C0180, 0x8D4D0184, 0x3C0B8000,
    0x256B0F04, 0x8D6B0000, 0xAD4B0180, 0xAD400184, *PUBLISH,
    0x3C0AA025, 0x3C0BE900, 0xAD4B0000, 0xAD400004, 15,
    0x3C058000, 0x24A507FC, 0x3C068000, 0x24C60A00, 0x3C078000,
    0x24E70C04, 0x00007025, 0x2444000C,
    # Raise SP and submit SyncFull. Bound the wait for both bits.
    *DISARM, 0x8D0A0008, 0x314A0021, 0xAC8A0000, *RAISE, 0x3C0AA410,
    0x340B0015, 0xAD4B000C, 0x3C0B0025, 0xAD4B0000, 0x256B0008, 0xAD4B0004,
    0x340B1000, 0x8D0A0008, 0x314A0021, 0x394F0021, 0x11E00007, 0x256BFFFF,
    0x1560FFFA, 0, 0x25CB0641, 0xAC4B0000, 0x100001C5, 0xAC8A0004,
    0xAC8A0004, 0x340A0802, 0xAD0A000C, 0x8D0A000C, 0xAC8A0008, *([0]*16),
    # CPU delivery and duplicate guard.
    0x400A6800, 0, 0x314A0400, 0xAC8A000C, 0x3C0A3400, 0x354A0401,
    0x408A6000, *([0]*(3*129)), 0x400A6000, 0, 0x314A0407, 0xAC8A0054,
    0x3C0A3400, 0x408A6000, 0, 0, 0, 0, *sample(22),
    0x25CE0001, 0x2DCA0005, 0x1540FE1F, 0x24840060,
    # Mask, acknowledge, restore and read back the original vector.
    *DISARM, 0x3C0A8000, 0xAD4C0180, 0xAD4D0184, *PUBLISH,
    0x3C0AA000, 0x8D4B0180, 0x018B6026, 0x8D4B0184, 0x01AB6826, 0x018D6025,
    0xAC4C0004, 0x400A6000, 0, 0x03E00008, 0xAC4A0008,
    # Entry one, selective acknowledgement, reassertion and ERET.
    0x080003C3, 0, 0x8C9A0010, 0x275A0001, 0xAC9A0010, 0x275AFFFF,
    0x17400097, 0, *entry(5, 5, 0xC5),
    0x39DA0001, 0x13400005, 0, *ACK_SP, 0x10000003, 0, *ACK_DP, *sample(9),
    0x39DA0004, 0x1340000A, 0, 0x39DA0001, 0x13400005, 0,
    *ACK_DP, 0x10000003, 0, *ACK_SP, *sample(11),
    0x31DA0002, 0x13400003, 0, *RAISE, *sample(13),
    0x39DA0002, 0x17400003, 0, *ACK_SP, *sample(15), *resume(6),
    # Entry two and abort path.
    0x275AFFFF, 0x17400034, 0, *entry(17, 6, 0x2C), 0x2DDA0003, 0x1740001D, 0,
    *ACK_SP, *ACK_DP, 0x8D1A0008, *([0]*16), *resume(7),
    0x3C1A3400, 0x375A0002, 0x409A6000, 0, 0, 0x3C1A8000, 0x275A0E08, *resume(26),
)


def check_image(disassembly, rom):
    symbols = re.findall(r'^([0-9a-f]{8}) <(probe_multi(?:_end)?)>:$', disassembly, re.M)
    if symbols != [(f'{BASE:08x}', 'probe_multi'), (f'{BASE+len(KERNEL):08x}', 'probe_multi_end')]:
        raise ValueError("missing, duplicate or relocated concurrent MI kernel")
    offset = 0x1000 + BASE - 0x80000400
    if rom[offset:offset+len(KERNEL)] != KERNEL:
        raise ValueError("concurrent MI kernel machine words changed")
    return BASE


if __name__ == "__main__":
    for name in ("next_multi", "next_multi-silent"):
        path = Path(__file__).resolve().parent / "build" / name
        check_image(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    print(f"next_multi pair: {len(KERNEL)//4} words checked at {BASE:#x}")
