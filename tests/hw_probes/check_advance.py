"""Independent machine words for the complete serialized SI kernel."""
import argparse
from pathlib import Path
import re
import struct

BASE = 0x80000690
SOURCES = (0x002B0100, 0x002DFFC0, 0x003107C0, 0x00284040)
ISSUE = 0xAD0C0010
ACK = 0xAD000018
REJECT = 0x800010C8
PAIR = ("next_advance", "next_advance-silent")


def status(off, complete=False):
    return [0x8D0E0018, 0x8D2F0008, 0x31CE100B, 0x31EF0002, 0xAC8E0000 | off,
            0xAC8F0004 + off, *([0x39CE1000, 0x39EF0002] if complete else []),
            0x01CF7025, 0x15C00000, 0]


def addr(off):
    return [0x8D0E0000, 0, 0xAC8E0000 | off]


def set_addr(off):
    return [0xAD0A0000, 15, *addr(off), 0x01CA7026, 0x15C00000, 0]


def frame(save):
    return [0x8D6EFFFC, 0x8D6F0040, *([0xAC8E0024, 0xAC8F0028] if save else []),
            0x39CE1357, 0x39EF2468, 0x01CFC825, 0x01602825, 0x34060010,
            0x3C07FE00, 0x8CAE0000, 0, 0x01C77026, 0x032EC825, 0x00003825,
            0x24C6FFFF, 0x14C0FFF9, 0x24A50004, *([0xAC99002C] if save else []),
            0x17200000, 0]


def trial(base):
    return [0x3C0A0000 | base >> 16, 0x354A0000 | (base & 65535), 0x3C0BA000, 0x016A5825,
            0x340E1357, 0x340F2468, 0xAD6EFFFC, 0xAD6F0040, 0x01602825, 0x34060010,
            0x3C07FE00, 0xACA70000, 0x00003825, 0x24C6FFFF, 0x14C0FFFC, 0x24A50004, 15,
            *frame(False), *status(0), *set_addr(8), ISSUE,
            0x8D0E0018, 0x8D0D0000, 0x8D0F0018, 0x31CE100B, 0x31EF100B,
            0xAC8E000C, 0xAC8D0010, 0xAC8F0014, 0x39D80001, 0x13000006, 0x39D81000,
            0x17000000, 0, 0x39F81000, 0x17000000, 0, 0x34194000, 0x39F81000,
            0x1300000A, 0x39F80001, 0x17000000, 0, 0x8D0F0018, 0x2739FFFF,
            0x1720FFF8, 0x31EF100B, 0x39F81000, 0x17000000, 0,
            *status(24, True), *addr(32), *frame(True), *addr(48), ACK, 15,
            *status(52), *addr(60), *([0]*16), *addr(64), 0x24840044]


def words():
    body = [0x00801825, 0x3C08A480, 0x3C09A430, 0x3C0C1FC0, 0x358C07C0,
            *status(4), 0x2484000C]
    for source in SOURCES:
        body.extend(trial(source))
    body += [0x3C0A0027, 0x354A5480, *set_addr(0), *status(4),
             0x3C024144, 0x34425631, 0x03E00008, 0xAC620000]
    if BASE + len(body)*4 != REJECT:
        raise ValueError("unexpected reject address")
    for i, w in enumerate(body):
        if w in (0x15C00000, 0x17000000, 0x17200000):
            body[i] |= len(body)-1-i
    return body + [0x34194000, 0x8D0E0018, 0, 0x31CE0003, 0x11C00005, 0x2739FFFF,
                   0x1720FFFA, 0, 0x03E00008, 0, ACK, 15, 0x03E00008, 0]


WORDS = words()
KERNEL = struct.pack(f">{len(WORDS)}I", *WORDS)


def check_image(disassembly, rom):
    symbols = re.findall(r"^([0-9a-f]{8}) <(probe_advance(?:_end)?)>:$", disassembly, re.M)
    if symbols != [("80000690", "probe_advance"), ("80001100", "probe_advance_end")]:
        raise ValueError("wrong SI advance kernel placement")
    if rom[0x1290:0x1290+len(KERNEL)] != KERNEL:
        raise ValueError("changed SI advance instructions")
    return BASE


def check(path):
    rom = path.with_suffix(".z64").read_bytes()
    check_image(path.with_suffix(".dis").read_text(), rom)
    return rom


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    args = parser.parse_args()
    for name in PAIR:
        check(args.build / name)
        print(f"{name} verified {len(WORDS)} words, {WORDS.count(ISSUE)} WR64B sites")
