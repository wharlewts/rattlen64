"""Pin all three vectors, TLB programming, faults, recovery and aborts."""
from pathlib import Path
import re
import struct

BASE = 0x80000690


def publish(offset):
    return [0, 0, 0xBD190000 + offset, 15, 0xBD100000 + offset, 0, 0, 0]


def install(offset, reg, tag):
    save = 0x8D000000 + (reg << 16) + offset
    return [save, save + 0x10004, 0x8D2B0000 + tag, 0xAD1A0000 + offset,
            0xAD0B0004 + offset, *publish(offset)]


def restore(offset, reg):
    store = 0xAD000000 + (reg << 16) + offset
    return [store, store + 0x10004, *publish(offset), 0x8D3A0000 + offset,
            0x8D3B0004 + offset, 0x0340D026 + (reg << 16), 0x0361D826 + (reg << 16),
            0x017A5825, 0x017B5825]


def invalid(vpn):
    return [0x40800000, 0x40801000, 0x40801800, 0x3C0B0000 | vpn, 0x408B5000,
            0, 0, 0, 0, 0x42000002, *([0]*8)]


def issue(cid, kind, addr, vector, cause):
    return [0x340A0000 + cid, 0x34060000 + kind, 0x3C070000 | (addr >> 16),
            0x34E70000 | (addr & 65535), 0x34080002 + vector,
            0x3C0B0000 | (kind & 1) << 15, 0x0C000294, 0x356B0000 | cause]


def record(index, fail):
    return [0xAC9A0000 + 4*index, 0x401B6800, 0x3C1A8000, 0x375A007C,
            0x037AD824, 0xAC9B0004 + 4*index, 0x401A7000, 0,
            0xAC9A0008 + 4*index, 0x17450000 | fail, 0]


KERNEL = struct.pack(
    ">377I",
    # Install all three trampoline tags. Stage a matching invalid page.
    0x27BDFFF0, 0xAFBF0000, 0x00801025, 0x24440010, 0x340A06A4,
    0x3C088000, 0x3C098000, 0x25290AC0, 0x8D3A0000,
    *install(0, 12, 4), *install(0x80, 14, 8), *install(0x180, 24, 12),
    *invalid(0x60),
    # No outer fault. Force both EPC placements for misses.
    *issue(1701, 1, 0xA0200002, 0x180, 16),
    *issue(1702, 0, 0x00400034, 0, 8),
    *issue(1703, 1, 0x00400034, 0, 8),
    *issue(1704, 1, 0x00601040, 0x180, 8),
    # Plain then delayed SYSCALL for each of the three load faults.
    *issue(1705, 2, 0xA0200002, 0x180, 16),
    *issue(1706, 3, 0xA0200002, 0x180, 16),
    *issue(1707, 2, 0x00400034, 0x180, 8),
    *issue(1708, 3, 0x00400034, 0x180, 8),
    *issue(1709, 2, 0x00601040, 0x180, 8),
    *issue(1710, 3, 0x00601040, 0x180, 8),
    # Completion, abort and cleanup.
    0x3C0A4E45, 0x354A5331, 0x1000000B, 0, 0x3C1A3400, 0x409A6000,
    *([0]*8), 0xAC4A0000, *invalid(0x8000), 0x340B001F, 0x408B0000,
    0x3C088000, 0x3C09A000, 0x00005825,
    *restore(0, 12), *restore(0x80, 14), *restore(0x180, 24),
    0xAC4B0004, 0x401A6000, 0x401B5000, 0xAC5A0008, 0xAC5B000C,
    0x8FBF0000, 0x03E00008, 0x27BD0010,
    # Trial dispatch, linked EPC literals, branch and ordinary faults.
    0x34035ABE, 0x00004825, 0x2CDA0002, 0x1740000D, 0, 0x30DA0001, 0x13400005, 0,
    0x3C058000, 0x24A50A78, 0x1000FF9B, 12, 0x3C058000, 0x24A50A88, 12,
    0x1000FF96, 0, 0x10C00005, 0, 0x3C058000, 0x24A50AA4, 0x1000FF90, 0x8CE30000,
    0x3C058000, 0x24A50AB4, 0x8CE30000, 0x1000FF8B, 0,
    # Trampoline and handler. Only the outer path can trigger another load.
    0x080002B4, 0x341A0000, 0x341A0080, 0x341A0180, 0x401B6000, 0,
    0x337B0007, 0x035BD025, 0x8C9B0000, 0x277B0001, 0xAC9B0000, 0x277BFFFF,
    0x17600020, 0, 0x2CDB0002, 0x17600023, 0, *record(1, 0xFF6F),
    0x000BD7C2, 0x001AD7C0, 0x375A0020, 0x177AFF6A, 0, 0x8C9A0004,
    0x3B5A0182, 0x1740FF66, 0, 0x30DA0001, 0x17400003, 0,
    0x1000FF61, 0x8CE30000, 0x8CE30000, 0x1000FF5E, 0,
    # Reject excess entries. Check vector, address and Cause before ERET.
    0x277BFFFF, 0x1760FF5B, 0, 0x2CDB0002, 0x1760FF58, 0,
    0x401B4000, 0, 0xAC9B001C, *record(4, 0xFF4A),
    0x176BFF48, 0, 0x8C9A0010, 0x1748FF45, 0, 0x8C9A001C, 0x1747FF42, 0,
    0x3C1A8000, 0x275A0C10, 0x409A7000, 0, 0, 0, 0, 0x42000018, 0x34090001,
    0x1000FF37, 0, *([0]*8), 0x401A6000, 0, 0xAC9A0020, 0xAC830024,
    0xAC8A0028, 0xAC89002C, 15, 0x3C1B3400, 0x175BFF25, 0, 0x341B5ABE,
    0x147BFF22, 0, 0x1520FF20, 0, 0x03E00008, 0x24840030,
)


def check_image(disassembly, rom):
    symbols = re.findall(r'^([0-9a-f]{8}) <(probe_nested(?:_end)?)>:$', disassembly, re.M)
    if symbols != [(f'{BASE:08x}', 'probe_nested'), (f'{BASE+len(KERNEL):08x}', 'probe_nested_end')]:
        raise ValueError("missing, duplicate or relocated nested exception kernel")
    offset = 0x1000 + BASE - 0x80000400
    if rom[offset:offset+len(KERNEL)] != KERNEL:
        raise ValueError("nested exception kernel machine words changed")
    return BASE


if __name__ == "__main__":
    for name in ("next_nested", "next_nested-silent"):
        path = Path(__file__).resolve().parent / "build" / name
        check_image(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    print(f"next_nested pair: {len(KERNEL)//4} words checked at {BASE:#x}")
