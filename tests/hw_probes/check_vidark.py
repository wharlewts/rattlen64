"""Check the full linked image, including the unchanged early Count loop."""
from argparse import ArgumentParser
from pathlib import Path
import re
import struct

from check_vibank import BASE, LOOP, SETUP as EARLY_SETUP, INTERVAL


def visit(cpu, screen, miss, blank):
    return struct.pack(">6I", 0x3c058028 + 16 * cpu, 0x3c150020 + 16 * screen,
                       0x3403369a if miss else 0x34031357, 0x3bc40000 + 2 * blank,
                       0x0c00026a, 0x34b42c40 if miss else 0x34b40c40)


# Preserve full VI_CTRL in s8. Entry failures jump to verification only.
ENTRY = EARLY_SETUP.replace(bytes.fromhex("314a0750"), bytes.fromhex("314a0770"))
ENTRY = ENTRY.replace(bytes.fromhex("afb70020"), bytes.fromhex("afb70020 afbe0024"))
ENTRY = ENTRY.replace(bytes.fromhex("3231030f"), bytes.fromhex("0220f025 3231030f"))
ENTRY = ENTRY.replace(bytes.fromhex("15400086"), bytes.fromhex("15400114"))
ENTRY = ENTRY.replace(bytes.fromhex("1580006a"), bytes.fromhex("158000f8"))
ORDER = [(0, 0, 0), (0, 0, 1), (0, 1, 0), (0, 1, 1),
         (1, 1, 1), (1, 1, 0), (1, 0, 1), (1, 0, 0)]
CALLS = b"".join(visit(cpu, cpu ^ other, miss, blank)
                 for cpu in (0, 1) for other, miss, blank in ORDER[::1 - 2*cpu])
GATES = bytes.fromhex("""
3c025644 1000007d 34424b31
3c080004 8e090010 00000000 312903fe 392a0204 11400005 2508ffff 1500fff9
00000000 10000072 34020003 ae150004 0000000f 8e090004 00000000 aec90000
3c080004 8e090010 00000000 312903fe 392a0050 11400005 2508ffff 1500fff9
00000000 10000062 34020004 ae040000 0000000f 8e0a0000 00000000 314a030f
000a5280 012a4825 aec90004 34080020 34010001 10000008
00000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000
00007825 0000c025 0000c825 00001025 00000000 00000000 00000000 00000000
""")
EXIT = bytes.fromhex("""
10200004 00000000 34080800 1000ffc8 34010000 8e080010 8e090000 ae1e0000
0000000f 8e0a0000 aecf000c 310803fe 3129030f 314a030f 00094a80 000a5d00
01094025 010b4025 aec80008 aed80010 aed90014 aec20018 15510003 34020005
03e00008 26d6001c ae1e0000 ae120004 0000000f 8e080000 8e090004 8e0a0008
3c0ba410 8d6b000c 3108030f 314a0fff 316b0770 01114026 01324826 01535026
aee801e0 aee901e4 aeea01e8 aeeb01ec aee20000 8fbf0000 8fb00004 8fb10008
8fb2000c 8fb30010 8fb40014 8fb50018 8fb6001c 8fb70020 8fbe0024 03e00008
27bd0030
""")
KERNEL = ENTRY + CALLS + GATES + INTERVAL + EXIT


def check_image(disassembly, rom):
    labels = re.findall(r"^([0-9a-f]{8}) <(probe_vidark(?:_end)?|vidark_loop)>:$", disassembly, re.M)
    if [(int(addr, 16), name) for addr, name in labels] != [
            (BASE, "probe_vidark"), (LOOP, "vidark_loop"), (BASE + len(KERNEL), "probe_vidark_end")]:
        raise ValueError("missing or moved VI mode kernel")
    off = 0x1000 + BASE - 0x80000400
    if rom[off:off + len(KERNEL)] != KERNEL:
        raise ValueError("VI mode instructions changed")
    return BASE


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    for name in ("next_vidark", "next_vidark-silent"):
        path = args.directory / name
        check_image(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    print(f"next_vidark pair verified {len(KERNEL)//4} words, timed loop at {LOOP:#x}")
