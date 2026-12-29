"""Verify entire linked VI width and scale kernels from independent word templates."""
from argparse import ArgumentParser
from pathlib import Path
import re
import struct

from check_vibank import BASE, LOOP, INTERVAL, SETUP


GEOMETRY = bytes.fromhex("8e0c0024 8e0d0030 3c0e03ff 35ce03ff 018e6024 3c0e0fff 35ce0fff 01ae6824")
ENTRY = bytes.fromhex("""
27bdffd0 afbf0000 afb00004 afb10008 afb2000c afb30010 afb40014 afb50018
afb6001c afb70020 afbe0024 0080b825 26f60028 3c10a440 8e110000 8e120004
8e130008 8e080018 8e09001c 3c0aa410 8d4a000c 3231030f 32730fff 310803ff
31290fff 314a0770 aef10004 aef20008 aef3000c aeea0014 aee80018 aee9001c
3908020d 39290c15 01485025 01495025 3a28020e 3a690140 01485025 01495025
3c080010 02484026 01485025
""") + GEOMETRY + bytes.fromhex("aeec0020 aeed0024")
# Same initialized buffers, target and alias as the early experiment.
BUFFERS = SETUP[44*4:].replace(bytes.fromhex("1580006a"), bytes.fromhex("1580012e"))
ORDER = [(0, 0, 0), (0, 0, 1), (0, 1, 0), (0, 1, 1),
         (1, 1, 1), (1, 1, 0), (1, 0, 1), (1, 0, 0)]


def interval(cpu, other, miss, half, scale):
    switch = 0x300 if scale else 0x340
    return struct.pack(">6I", 0x3c058028 + 16*cpu, 0x3c150020 + 16*(cpu ^ other),
                       0x3403369a if miss else 0x34031357, 0x3bc40000 + half*switch,
                       0x0c0002f7, 0x34b42c40 if miss else 0x34b40c40)


def wait(half, stage, offset):
    return struct.pack(">11I", 0x3c080004, 0x8e090010, 0, 0x312903fe, 0x392a0000 + half,
                       0x11400005, 0x2508ffff, 0x1500fff9, 0, 0x10000000 + offset, 0x34020000 + stage)


def kernel(key):
    if key not in ("width", "scale"):
        raise ValueError("unknown VI experiment")
    scale = key == "scale"
    reg = 48 if scale else 36
    compare = bytes.fromhex("8eee0020 01a46826 018e6026" if scale else "8eee0024 01846026 01ae6826")
    buf = ENTRY + bytes.fromhex("01a0f025" if scale else "0180f025")
    buf += bytes.fromhex("3c0e006c 35ce02ec 018e6026 39ad0200 014c5025 014d5025 1540014a 34020001")
    buf += BUFFERS
    for cpu in (0, 1):
        for other, miss, half in (ORDER[::-1] if cpu else ORDER):
            buf += interval(cpu, other, miss, half, scale)
    buf += wait(516, 5, 0xab) + bytes.fromhex("3c025649 100000a8")
    buf += bytes.fromhex("34425331" if scale else "34425731") + bytes(19*4)
    buf += bytes.fromhex("00007825 0000c025 0000c825 00001025") + bytes(16) + INTERVAL
    buf += bytes.fromhex("""
        10200004 00000000 34080800 1000ffc8 34010000 8e080010 8e090000 8e0a0004 8e0b0008
    """) + GEOMETRY + bytes.fromhex("""
        310803fe 3129030f 316b0fff 00084280 00094d00 01094025 8ec90004 01555026
        01094025 01735826 004a1025 004b1025
    """) + compare + bytes.fromhex("""
        004c1025 004d1025 aec80004 aecf000c aed80010 aed90014 aec20018 14400038
        34020007 03e00008 26d6001c
    """)
    buf += wait(516, 3, 0x2b) + struct.pack(">3I", 0xae150004, 0xae040000 + reg, 15)
    buf += wait(80, 4, 0x1d) + bytes.fromhex("aec90004 8e0a0004 8e0b0000") + GEOMETRY
    buf += bytes.fromhex("aeca0000 01555026 316b030f 01715826 014b5025")
    buf += bytes.fromhex("aecd0008" if scale else "aecc0008") + compare
    buf += bytes.fromhex("014c5025 014d5025 15400005 34020006 34080020 34010001 1000ff6d 00000000")
    buf += struct.pack(">I", 0xae1e0000 + reg) + bytes.fromhex("""
        ae120004 0000000f 8e080000 8e090004 8e0a0008 3c0ba410 8d6b000c 3108030f
        314a0fff 316b0770 01114026 01324826 01535026 aee801e8 aee901ec aeea01f0 aeeb01f4
    """) + GEOMETRY + bytes.fromhex("""
        8ee80020 8ee90024 01886026 01a96826 aeec01f8 aeed01fc aee20000 8fbf0000
        8fb00004 8fb10008 8fb2000c 8fb30010 8fb40014 8fb50018 8fb6001c 8fb70020
        8fbe0024 03e00008 27bd0030
    """)
    return buf


def check_image(key, disassembly, rom):
    labels = re.findall(r"^([0-9a-f]{8}) <(probe_viwidth(?:_end)?|viwidth_loop)>:$", disassembly, re.M)
    words = kernel(key)
    if [(int(addr, 16), name) for addr, name in labels] != [
            (BASE, "probe_viwidth"), (LOOP, "viwidth_loop"), (BASE + len(words), "probe_viwidth_end")]:
        raise ValueError("missing or moved VI geometry kernel")
    off = 0x1000 + BASE - 0x80000400
    if rom[off:off+len(words)] != words:
        raise ValueError("VI geometry instructions changed")
    return BASE


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("study", choices=("width", "scale"))
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    for suffix in ("", "-silent"):
        path = args.directory / ("next_vi" + args.study + suffix)
        check_image(args.study, path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    print(f"{args.study} pair verified {len(kernel(args.study))//4} words, loop at {LOOP:#x}")
