"""Verify the linked VI bank experiment before model or physical use."""
from argparse import ArgumentParser
from pathlib import Path
from functools import partial
from types import SimpleNamespace
import re
import struct


BASE = 0x800006a0
LOOP = 0x80000a80
SETUP = bytes.fromhex("""
27bdffd0 afbf0000 afb00004 afb10008 afb2000c afb30010 afb40014 afb50018
afb6001c afb70020 0080b825 26f60020 3c10a440 8e110000 8e120004 8e130008
8e080018 8e09001c 3c0aa410 8d4a000c 3231030f 32730fff 310803ff 31290fff
314a0750 aef10004 aef20008 aef3000c aeea0014 aee80018 aee9001c 3908020d
39290c15 01485025 01495025 3a28020e 3a690140 01485025 01495025 3c080010
02484026 01485025 15400086 34020001 3c08a020 3c09a030 3c0a0843 354a0843
3c0b0001 ad0a0000 ad2a0000 25080004 256bffff 1560fffb 25290004 0000000f
3c0b0001 00006025 2508fffc 2529fffc 8d0d0000 8d2e0000 01aa6826 01ca7026
018d6025 018e6025 256bffff 1560fff6 00000000 aeec0010 1580006a 34020002
34061357 34072468 3c088028 bd110c40 bd112c40 3c08a028 ad060c40 ad070c48
3409369a ad092c40 ad072c48 3c088038 bd110c40 bd112c40 3c08a038 ad060c40
ad070c48 3409369a ad092c40 ad072c48 0000000f
""")


def call(cpu, origin, conflict, shift=0):
    return struct.pack(">5I", 0x3c058028 + 16 * cpu, 0x3c150020 + 16 * origin + shift,
                       0x3403369a if conflict else 0x34031357, 0x0c000274,
                       0x34b42c40 if conflict else 0x34b40c40)


FORWARD = [call(cpu, cpu ^ other, conflict)
           for cpu in (0, 1) for other in (0, 1) for conflict in (False, True)]
RESTORE = bytes.fromhex("""
3c025649 34424231 ae120004
0000000f 8e080000 8e090004 8e0a0008 3c0ba410 8d6b000c 3108030f 314a0fff
316b0770 01114026 01324826 01535026 aee801e0 aee901e4 aeea01e8 aeeb01ec
aee20000 8fbf0000 8fb00004 8fb10008 8fb2000c 8fb30010 8fb40014 8fb50018
8fb6001c 8fb70020 03e00008 27bd0030
""")
GATES = bytes.fromhex("""
3c080004 8e090010 00000000 312903fe
392a0204 11400005 2508ffff 1500fff9 00000000 1000ffd9 34020003 ae150004
0000000f 8e090004 00000000 aec90000 3c080004 8e090010 00000000 312903fe
392a0050 11400005 2508ffff 1500fff9 00000000 1000ffc9 34020004 aec90004
34080020 34010001 10000005 00000000 00000000 00000000 00000000 00000000
00007825 0000c025 0000c825 00001025 00000000 00000000 00000000 00000000
""")
INTERVAL = bytes.fromhex("""
02806825 8dad0000 00000000 01a36826 004d1025 00000000 00000000 00000000
40094800 400d4800 400e4800 00000000 8caa0c40 01465026 004a1025 01c97023
400b4800 400c4800 400a4800 00000000 39ce0001 032ec825 01a97023 030ec021
000e7042 032ec825 014b7023 39ce0001 032ec825 018b7023 000e7042 032ec825
012d4821 016c5821 01697023 01ee7821 8cac0c48 00000000 01876026 004c1025
00000000 2508ffff 1500ffd5 00000000
""")
TAIL = bytes.fromhex("""
10200004 00000000 34080800 1000ffc8
34010000 8e080010 aecf000c 310803fe aec80008 aed80010 aed90014 aec20018
03e00008 26d6001c
""")
KERNEL = SETUP + b"".join(FORWARD + FORWARD[::-1]) + RESTORE + GATES + INTERVAL + TAIL


MID_SETUP = SETUP.replace(bytes.fromhex("3c08a020 3c09a030"), bytes.fromhex("3c08a021 3c09a031"))
MID_FORWARD = [call(cpu, cpu ^ other, conflict, shift=1)
               for cpu in (0, 1) for other in (0, 1) for conflict in (False, True)]
MID_GATES = GATES.replace(bytes.fromhex("392a0050"), bytes.fromhex("392a0100"))
MID_KERNEL = MID_SETUP + b"".join(MID_FORWARD + MID_FORWARD[::-1]) + RESTORE + MID_GATES + INTERVAL + TAIL


def check_image(disassembly, rom, *, kernel=KERNEL):
    symbols = re.findall(r"^([0-9a-f]{8}) <(probe_vibank(?:_end)?|vibank_loop)>:$", disassembly, re.M)
    if [(int(addr, 16), name) for addr, name in symbols] != [
            (BASE, "probe_vibank"), (LOOP, "vibank_loop"), (BASE + len(kernel), "probe_vibank_end")]:
        raise ValueError("missing or moved VI kernel symbol")
    off = 0x1000 + BASE - 0x80000400
    if rom[off:off + len(kernel)] != kernel:
        raise ValueError("VI instructions changed")
    return BASE


MID = SimpleNamespace(KERNEL=MID_KERNEL, check_image=partial(check_image, kernel=MID_KERNEL))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--mid", action="store_true")
    args = parser.parse_args()
    group = "next_vimid" if args.mid else "next_vibank"
    kernel = MID_KERNEL if args.mid else KERNEL
    for name in (group, group + "-silent"):
        path = args.directory / name
        check_image(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes(), kernel=kernel)
    print(f"{group} pair verified {len(kernel)//4} words, timed loop at {LOOP:#x}")
