"""Pin the one-shot SI experiment, including arm consumption and all exits."""
import hashlib
from pathlib import Path
import re
import struct

BASE = 0x80000690
DIS_SHA256 = "d04e602f129af84f34f61c8c9cf3ba0181fd66d46dc6af2dd0d97f22ee98c9ed"
NAME = "next_busy-silent"
PAYLOAD_SHA256 = "a7cc786358a7f36ed7ff038be6ec83ede67d064628aa3dd23a85bb7d57a190de"


def arm():
    # Each PI poll branches to the sole refusal path on PI error or timeout.
    words = [0x34080001, 0x14A80182, 0x3C080080, 0x14C80180, 0, 0x8CEA0000,
             0x8CEB0004, 0x1140017C, 0x3C08A460, 0x1160017A, 0x3C09B3F0,
             0x35290F80, 0x3C0C4255, 0x358C5331, 0x3C0DBDAA, 0x35ADACCE]

    def ready():
        distance = (0x80000CA0 - BASE)//4 - len(words)
        words.extend([0x340E4000, 0x8D0F0010, 0, 0x31F80004, 0x17000000 + distance - 5,
                      0x31F80003, 0x13000005, 0x25CEFFFF, 0x15C0FFF8, 0,
                      0x10000000 + distance - 11, 0])

    def require(offset, reg):
        ready()
        delta = (0x80000CA0 - BASE)//4 - len(words) - 3
        words.extend([0x8D2F0000 + offset, 0, 0x15E00000 + (reg << 16) + delta, 0])

    for off, reg in [(0, 12), (4, 10), (8, 11), (12, 13), (64, 10), (68, 11)]:
        require(off, reg)
    for off in (0, 4, 8, 12):
        ready()
        words.extend([0xAD200000 + off, 15])
    ready()
    words.extend([0x8D2F0040, 0])
    for _ in range(2):
        for off, reg in [(64, 10), (0, 0), (4, 0), (8, 0), (12, 0), (68, 11)]:
            require(off, reg)
    ready()
    return words + [0x10000003, 0, 0x03E00008, 0x00001025]


def snapshot(off):
    return [0x8D0F0018, 0x8D380008, 0x31EF100B, 0x33180002, 0xAC8F0000 + off, 0xAC980004 + off]


def idle(delta, stage):
    return [0x340E4000, 0x8D0F0018, 0, 0x31F80003, 0x13000005, 0x25CEFFFF,
            0x15C0FFFA, 0, 0x10000000 + delta, 0x34020000 + stage]


def reject(delta, stage, payload=False):
    return [(0x17200000 if payload else 0x15C00000) + delta, 0x34020000 + stage]


def trial(off, stage, branches, extra):
    b = branches
    guard = [0x8D6EFFFC, 0x8D6F0080]
    compare = [0x39CE1357, 0x39EF2468, 0x01CF7025]
    reissue = [0x39F80001, 0x17000003, 0, 0xAD0C0010, 0x340D0001] if extra else []
    # First sample BUSY or COMPLETE. Second COMPLETE goes to mandatory
    # IRQ check. Any other second sample requires two BUSY samples.
    gate = idle(b[4], stage+4) if extra else [
        0x39EE0001, 0x11C00003, 0x39EE1000, *reject(193, 13),
        0x3B0E1000, 0x11C00014, 0x3B0E0001, *reject(188, 13),
        0x39EE0001, *reject(185, 13), 0x34194000, 0x8D0F0018, 0,
        0x31EF100B, 0x39EE1000, 0x11C00008, 0x39EE0001, *reject(176, 13),
        0x2739FFFF, 0x1720FFF6, 0, 0x100000AB, 0x3402000E,
    ]
    mask = [0x31EF1003] if extra else []
    source = [0x01602825, 0x34060010, 0x3C07FE00, 0x8CAE0000, 0x8CAF0040,
              0x01C77026, 0x01E77826, 0x01CF7025, 0x032EC825, 0x00003825,
              0x24C6FFFF, 0x14C0FFF7, 0x24A50004]
    return [
        *guard, *compare[:2], 0x01CFC825, *source, *reject(b[0], stage, True),
        *snapshot(0)[:4], 0x01F87025, *reject(b[1], stage+1),
        0xAD0A0000, 0x8D0E0000, 0xAC8E0000 + off, 0x01CA7026, *reject(b[2], stage+2),
        # Exactly one WR64B plus the optional same-address reissue.
        0x00006825, 0xAD0C0010, 0x8D0F0018, 0, 0x31EF100B, *reissue, 0x8D180018,
        0xAC8F0004 + off, 0xAC8D0008 + off, 0x3318100B, 0xAC98000C + off, *gate,
        *snapshot(off+16), *mask, 0x39EF1000, 0x3B180002,
        0x01F87025, *reject(b[5], stage+5), *guard, 0xAC8E0018 + off, 0xAC8F001C + off,
        *compare, *reject(b[6], stage+6),
        0x0000C825, *source, 0x0019C82B, 0xAC990020 + off, *reject(b[7], stage+7, True),
        0x8D0E0000, 0xAC8E0024 + off, 0x01CA7026, *reject(b[8], stage+8), 0xAD000018,
        15, *snapshot(off+40), *mask, 0x01F87025, *reject(b[9], stage+9),
    ]


WORDS = [
    *arm(), 0x3C08A480, 0x3C09A430, 0x3C0C1FC0, 0x358C07C0,
    *snapshot(4), 0x01F87025, *reject(270, 1), 0xAD000018, 15,
    *snapshot(12), 0x01F87025, *reject(259, 3),
    0x3C0A002B, 0x354A0100, 0x3C0BA000, 0x016A5825, 0x340E1357, 0x340F2468,
    0xAD6EFFFC, 0xAD6F0080, 0x01602825, 0x34060010, 0x3C07FE00, 0xACA70000,
    0xACA70040, 0x00003825, 0x24C6FFFF, 0x14C0FFFB, 0x24A50004, 15,
    *trial(20, 10, (221, 214, 208, None, None, 160, 151, 133, 128, 117), False),
    *trial(68, 20, (97, 90, 84, None, 59, 47, 38, 20, 15, 3), True),
    0x3C024255, 0x34425331,
    # Secondary drain and unconditional status ACK.
    0x340E4000, 0x8D0F0018, 0, 0x31F80003, 0x13000003, 0x25CEFFFF,
    0x15C0FFFA, 0, 0xAC980074, 0xAD000018, 15, *snapshot(120), 15, 0xAC820000, 0x03E00008, 0x34020001,
]
KERNEL = struct.pack(">693I", *WORDS)


def check_image(disassembly, rom):
    names = re.findall(r"^([0-9a-f]{8}) <(probe_busy(?:_end)?)>:$", disassembly, re.M)
    if names != [("80000690", "probe_busy"), ("80001164", "probe_busy_end")]:
        raise ValueError("unexpected SI busy symbols")
    lines = re.findall(r"^([0-9a-f]{8}):[ \t]+([0-9a-f]{8})\b", disassembly, re.M)
    linked = b"".join(struct.pack(">II", int(pc, 16), int(w, 16)) for pc, w in lines)
    if hashlib.sha256(linked).hexdigest() != DIS_SHA256:
        raise ValueError("unexpected linked boot, transport or probe instructions")
    actual = [(int(pc, 16), int(word, 16)) for pc, word in lines
              if BASE <= int(pc, 16) < BASE + len(KERNEL)]
    if actual != [(BASE + i*4, w) for i, w in enumerate(WORDS)]:
        raise ValueError("unexpected SI busy disassembly")
    if rom[0x1290:0x1290 + len(KERNEL)] != KERNEL:
        raise ValueError("unexpected SI busy machine words")
    if hashlib.sha256(rom[4096:]).hexdigest() != PAYLOAD_SHA256:
        raise ValueError("expected the exact silent payload after the 4 KiB header")
    return BASE


def check(directory):
    path = Path(directory) / NAME
    payload = path.with_suffix(".bin").read_bytes()
    check_image(path.with_suffix(".dis").read_text(), bytes(4096) + payload)
    return path.with_suffix(".bin")
