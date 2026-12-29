"""Pin the offline-only SI experiment, including all exits and the EMUX stub."""
import hashlib
from pathlib import Path
import re
import struct

BASE = 0x80000690
CLEANUP = 0x80000AA4
NAME = "next_overlap-silent"
ROM_SHA256 = "284ae741fd245f8028b7af9874dd8f701309113173e9744de1713752ca72c197"


def snapshot(off):
    return [0x8D0F0018, 0x8D380008, 0x31EF100B, 0x33180002, 0xAC8F0000 + off, 0xAC980004 + off]


def idle(delta, stage):
    return [0x340E4000, 0x8D0F0018, 0, 0x31F80003, 0x13000005, 0x25CEFFFF,
            0x15C0FFFA, 0, 0x10000000 + delta, 0x34020000 + stage]


def reject(delta, stage, payload=False):
    return [(0x14E00000 if payload else 0x15C00000) + delta, 0x34020000 + stage]


def trial(off, addr, stage, branches, extra):
    b = branches
    guard = [0x8D6EFFFC, 0x8D6F0040]
    compare = [0x39CE1357, 0x39EF2468, 0x01CF7025]
    reissue = [0x39F80001, 0x17000003, 0, 0xAD0C0004, 0x340D0001] if extra else []
    gate = [] if extra else [0x31EE000A, 0x3318000A, 0x01D87025, *reject(b[3], stage+3)]
    mask = [0x31EF1003] if extra else []
    return [
        # Poison and verify guards, require idle and acknowledged, check destination.
        0x3C0A002B, 0x354A0000 + addr, 0x3C0BA000, 0x016A5825, 0x340E1357,
        0x340F2468, 0xAD6EFFFC, 0xAD6F0040, 0x01602825, 0x34060010, 0x2407FFFF,
        0xACA70000, 0x24C6FFFF, 0x14C0FFFD, 0x24A50004, 15, *guard, *compare,
        *reject(b[0], stage), *snapshot(0)[:4], 0x01F87025, *reject(b[1], stage+1),
        0xAD0A0000, 0x8D0E0000, 0xAC8E0000 + off, 0x01CA7026, *reject(b[2], stage+2),
        # Exactly one RD64B plus the optional same-address reissue.
        0x00006825, 0xAD0C0004, 0x8D0F0018, 0, 0x31EF100B, *reissue, 0x8D180018,
        0xAC8F0004 + off, 0xAC8D0008 + off, 0x3318100B, 0xAC98000C + off, *gate,
        *idle(b[4], stage+4), *snapshot(off+16), *mask, 0x39EF1000, 0x3B180002,
        0x01F87025, *reject(b[5], stage+5), *guard, 0xAC8E0018 + off, 0xAC8F001C + off,
        *compare, *reject(b[6], stage+6),
        # Reduce 16 words to a single nonzero flag. No sample contents leave the guest.
        0x01602825, 0x34060010, 0x00003825, 0x8CAE0000, 0x24C6FFFF, 0x00EE3825,
        0x14C0FFFC, 0x24A50004, 0x0007382B, 0xAC870020 + off, *reject(b[7], stage+7, True),
        0x8D0E0000, 0xAC8E0024 + off, 0x01CA7026, *reject(b[8], stage+8), 0xAD000018,
        15, *snapshot(off+40), *mask, 0x01F87025, *reject(b[9], stage+9),
    ]


WORDS = [
    0x00004025, 0x42800060, 0x15000003, 0, 0x03E00008, 0,
    0x3C08A480, 0x3C09A430, 0x3C0C1FC0, *snapshot(4),
    0x31EE0008, *reject(244, 1), *idle(234, 2), 0xAD000018, 15,
    *snapshot(12), 0x01F87025, *reject(223, 3),
    *trial(20, 0x100, 10, (200, 193, 187, 172, 162, 151, 142, 130, 125, 114), False),
    *trial(68, 0x200, 20, (91, 84, 78, None, 53, 41, 32, 20, 15, 3), True),
    0x3C024F56, 0x34424C31,
    # Secondary drain and unconditional status ACK.
    0x340E4000, 0x8D0F0018, 0, 0x31F80003, 0x13000003, 0x25CEFFFF,
    0x15C0FFFA, 0, 0xAC980074, 0xAD000018, 15, *snapshot(120), 15, 0x03E00008, 0xAC820000,
]
KERNEL = struct.pack(">281I", *WORDS)


def check_image(disassembly, rom):
    names = re.findall(r"^([0-9a-f]{8}) <(probe_overlap(?:_end)?)>:$", disassembly, re.M)
    if names != [("80000690", "probe_overlap"), ("80000af4", "probe_overlap_end")]:
        raise ValueError("unexpected SI overlap symbols")
    lines = re.findall(r"^([0-9a-f]{8}):[ \t]+([0-9a-f]{8})\b", disassembly, re.M)
    actual = [(int(pc, 16), int(word, 16)) for pc, word in lines
              if BASE <= int(pc, 16) < BASE + len(KERNEL)]
    if actual != [(BASE + i*4, w) for i, w in enumerate(WORDS)]:
        raise ValueError("unexpected SI overlap disassembly")
    if rom[0x1290:0x1290 + len(KERNEL)] != KERNEL:
        raise ValueError("unexpected SI overlap machine words")
    if hashlib.sha256(rom).hexdigest() != ROM_SHA256:
        raise ValueError("expected the pinned silent EMUX image")
    return BASE


def check(directory):
    path = Path(directory) / NAME
    check_image(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    return path.with_suffix(".z64")
