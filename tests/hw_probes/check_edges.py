"""Pin every measured word, reconstructing commands from the action matrix."""
import struct

import edges
from ip2_kernel import BASE, check, verify_pair

END = 0x80001828
DP_INIT = (
    0x34090800, 0xAD890000, 0x8D890008, 0x31290020, 0x15200031, 0xAC890000,
    0x3C0AA025, 0x3C09E900, 0xAD490000, 0xAD400004, 0xF, 0x3C0AA410,
    0x34090015, 0xAD49000C, 0x3C090025, 0xAD490000, 0x25290008, 0xAD490004,
    0x3C0B0008, 0x8D890008, 0x31290020, 0x15200005, 0x256BFFFF, 0x1560FFFB,
    0, 0x1000001C, 0,
)


def dispatch(actions):
    words = [0x03E03025]
    for n, (source, pending, enabled, after, unmasked) in enumerate(actions):
        selector = source ** 2  # SP command pair at bits 0–1, DP at 10–11
        mask = 0x555 + selector * enabled
        setup = 16 if source == 1 and pending else 8
        if source == 1 and n in (2, 3, 6, 7, 8, 9):
            target = 0x25030010  # SP_STATUS
            command = 16 if after else 8
        else:
            target = 0x2583000C  # MI_MASK
            command = selector << unmasked
        for cache in (0, 0xBCB00060):
            words.extend((0x0C000200, 0x34070000 | source, 0x340F0000 | mask,
                          0x34180000 | setup, target, 0x340E0000 | command,
                          cache, 0xF, 0x00A0F809, 0, 0xAC820004, 0x24840004))
    return words + [0x00C00008, 0]


def trial(gap, offset):
    return [
        0x340A00AE, 0xAD0A0010, 0xAD8F000C, 0xAD180010, 0x8D82000C, 0x8D980008,
        0x3042003F, 0x00021600, 0x0307C024, 0x0018C400, 0x00581025,
        *([0] * (2 + offset // 4)), 0x40096800, 0, 0, 0xAC6E0000, *([0] * gap),
        0x40186800, 0, 0x8D8A0008, 0x8D8B000C, 0, 0, 0x400D6800, 0,
        0x33180400, 0x00581025, 0x31290400, 0x00094842, 0x00491025, 0x31AD0400,
        0x000D6840, 0x004D1025, 0x01475024, 0x000A502B, 0x004A1025, 0x316B003F,
        0x000B5840, 0x03E00008, 0x004B1025,
    ]


def expected_kernel(profile, dp):
    words = [0x03E0C825, 0x3C08A404, 0x3C0CA430, 0x34090555, 0xAD89000C]
    if dp:
        words.extend(DP_INIT)
        words.extend([0x3C0F5052, 0x35EF4431])
    else:
        words.extend([0x3C0F4544, 0x35EF4731])
    words.append(0xAC8F0000)
    starts = range(0x1100, 0x1880, 320)
    for start in starts:
        words.extend([0x3C058000, 0x34A50000 | start, 0x0C000240, 0])
    words.extend([0x34090555, 0xAD89000C, 0x34090008, 0xAD090010])
    if dp:
        words.extend([0x34090800, 0xAD890000])
    words.extend([0x03200008, 0])
    words.extend([0] * (0x170 // 4 - len(words)))
    words.extend(0xBCB40000 + offset for offset in range(0, 320, 32))
    words.extend([0x03E00008, 0xF])
    words.extend([0] * (0x270 // 4 - len(words)))
    words.extend(dispatch(profile.ACTIONS))
    for start, gap in zip(starts, profile.GAPS, strict=True):
        words.extend([0] * ((0x80000000 + start - BASE) // 4 - len(words)))
        words.extend(trial(gap, profile.OFFSET))
    return struct.pack(f">{len(words)}I", *words)


KERNEL = expected_kernel(edges, False)


def check_image(disassembly, rom):
    return check("edges", END, KERNEL, disassembly, rom)


if __name__ == "__main__":
    verify_pair("edges", check_image)
