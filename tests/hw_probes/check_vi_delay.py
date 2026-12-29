"""Check the offline stub, every kernel word and the linked delay path."""
from argparse import ArgumentParser
from pathlib import Path
from struct import pack

from audit_pair import digest, require
from check_vipos import BASE, check_image, kernel

GATE = 0x80000d80
CLEAR = 0x80000a60
JUMP = 0x80000de0
EXIT = 0x80000df4
BRANCH = 0x80000b3c
CONTROL = 0x03f00fc8
PROFILES = ("vi_delay", "vi_delay-silent")


def offset(pc):
    return 0x1000 + pc - 0x80000400


def branch(pc, target):
    return ((target-pc-4)//4) & 0xffff


def gate():
    return pack(">31I",
                0x33faffff, 0x3b5a08e8, 0x17400000 | branch(GATE+8,CLEAR), 0,
                0x3c1aa400, 0x8f5a0008, 0, 0x001ad202, 0x335a00ff, 0x3b5a0001,
                0x17400000 | branch(GATE+40,CLEAR), 0,
                0x3c1bb3f0, 0x8f7b0000 | (CONTROL & 65535), 0, 0x337b0003,
                0x001bd880, 0x3c1a8000, 0x275a0000 | (EXIT & 65535), 0x035bd023,
                0, 0, 0, 0, 0x03400008, 0x0000d025, 0, 0, 0,
                0x10000000 | branch(EXIT,CLEAR), 0x0000d825)


def verify(dis, rom):
    require(len(rom) == 0x101000 and rom[:4] == bytes.fromhex("80371240"), "image format")
    pos = offset(BRANCH)
    require(rom[pos:pos+4] == pack(">I",0x10000000 | branch(BRANCH,GATE)), "gate dispatch")
    original = kernel("240")[BRANCH-BASE:BRANCH-BASE+4]
    check_image("240",dis,rom[:pos]+original+rom[pos+4:])
    require(rom[offset(GATE):offset(EXIT)+8] == gate(), "bad gate")
    require(rom[offset(0x800008e0):offset(0x800008e4)] == pack(">I",0x0c0002f7), "wrong visit")


def load(root, profile):
    require(profile in PROFILES, "unknown observer")
    path = root/profile
    rom = path.with_suffix(".z64").read_bytes()
    verify(path.with_suffix(".dis").read_text(), rom)
    return rom


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    args = cli.parse_args()
    for name in PROFILES:
        print(name,digest(load(args.directory,name)))
