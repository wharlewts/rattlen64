"""Pin the no-DMA SI register kernel including both unmasked observations."""
from pathlib import Path
import re
import struct

BASE = 0x80000690
SETUP = bytes.fromhex("00801825 24840004 3c05a480 3c06a430")
IDLE = bytes.fromhex("""
8ca80018 8cc90008 3108100b 31290002 ac880000 ac890004 24840008
31080003 11000003 00000000 03e00008 00000000
""")
ACK = bytes.fromhex("aca00018 0000000f")
RAW_PAIR = bytes.fromhex("aca80000 8ca90000 8ccb0008 0000000f 8caa0000 ac890000 ac8a0004 24840008")
RETURN = bytes.fromhex("3c025349 34425731 03e00008 ac620000")


def pairs(*values):
    return b"".join(struct.pack(">II", 0x3c080000 | w >> 16, 0x35080000 | (w & 0xffff))
                    + RAW_PAIR for w in values)


KERNEL = (
    SETUP + IDLE + ACK + IDLE
    + pairs(0x00275480, 0x002b32c0, 0x002b32c1, 0x002b32c3, 0x002b32c2,
            0x002b32c6, 0x002b32c7, 0x002b32c5, 0x002b32c4, 0x00275480) + IDLE
    + pairs(0x00275480, 0x006b32cc, 0x006b32cd, 0x006b32cf, 0x006b32ce,
            0x006b32ca, 0x006b32cb, 0x006b32c9, 0x006b32c8, 0x00275480) + IDLE
    + pairs(0x00275480, 0x0030fffb, 0x0070ffff, 0x00310001, 0x00710005,
            0x00310006, 0x00710002, 0x0030fffc, 0x0070fff8, 0x00275480) + IDLE
    + pairs(0xff2c3ffc, 0x012c3ffc, 0x022c3ffc, 0x042c3ffc, 0x082c3ffc,
            0x102c3ffc, 0x202c3ffc, 0x402c3ffc, 0x802c3ffc, 0x002c3ffc) + IDLE
    + pairs(0xff6c4000, 0xfe6c4000, 0xfd6c4000, 0xfb6c4000, 0xf76c4000,
            0xef6c4000, 0xdf6c4000, 0xbf6c4000, 0x7f6c4000, 0x006c4000) + IDLE
    + pairs(0x00275480) + ACK + IDLE + RETURN
)


def check_image(disassembly, rom):
    names = re.findall(r"^([0-9a-f]{8}) <(probe_siword(?:_end)?)>:$", disassembly, re.M)
    if [(int(addr, 16), name) for addr, name in names] != [
            (BASE, "probe_siword"), (BASE + len(KERNEL), "probe_siword_end")]:
        raise ValueError("missing, duplicate or relocated SI word kernel")
    off = 0x1000 + BASE - 0x80000400
    if rom[off:off + len(KERNEL)] != KERNEL:
        raise ValueError("SI word instructions changed")
    return BASE


if __name__ == "__main__":
    for name in ("next_siword", "next_siword-silent"):
        path = Path(__file__).resolve().parent / "build" / name
        check_image(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    print(f"next_siword pair verified {len(KERNEL)//4} words at {BASE:#x}")
