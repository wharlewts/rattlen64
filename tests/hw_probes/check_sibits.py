"""Pin every SI readback and verify the absence of PIF commands."""
from pathlib import Path
import re
import struct

BASE = 0x80000690
SETUP = bytes.fromhex("00801825 24840004 3c05a480 3c06a430 3c0700ff 34e7ffff")
SAMPLE = bytes.fromhex("""
8ca80018 8cc90008 3108100b 31290002 ac880000 ac890004 24840008
31080003 11000003 00000000 03e00008 00000000
""")
ACK = bytes.fromhex("aca00018 0000000f")
PAIR = bytes.fromhex("""
aca80000 8ca90000 0000000f 8caa0000 00000000 01274824 01475024 ac890000 ac8a0004 24840008
""")
RETURN = bytes.fromhex("3c025349 34424231 03e00008 ac620000")


def write_and_read(address):
    return struct.pack(">II", 0x3c080000 | (address >> 16), 0x35080000 | (address & 0xffff)) + PAIR


def sweep(first, step):
    control = write_and_read(0x0027a9c0)
    body = b"".join(write_and_read(first + step * i) for i in range(8))
    return control + body + control + SAMPLE


KERNEL = (SETUP + SAMPLE + ACK + SAMPLE
          + sweep(0x00275480, 1) + sweep(0x00675487, -1) + sweep(0x00675488, 1)
          + sweep(0x0027548f, -1) + sweep(0x00275487, -1)
          + write_and_read(0x00275480) + ACK + SAMPLE + RETURN)


def check_image(disassembly, rom):
    names = re.findall(r"^([0-9a-f]{8}) <(probe_sibits(?:_end)?)>:$", disassembly, re.M)
    if [(int(addr, 16), name) for addr, name in names] != [
            (BASE, "probe_sibits"), (BASE + len(KERNEL), "probe_sibits_end")]:
        raise ValueError("missing, duplicate or relocated SI readback kernel")
    off = 0x1000 + BASE - 0x80000400
    if rom[off:off + len(KERNEL)] != KERNEL:
        raise ValueError("SI readback instructions changed")
    return BASE


if __name__ == "__main__":
    for name in ("next_sibits", "next_sibits-silent"):
        path = Path(__file__).resolve().parent / "build" / name
        check_image(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    print(f"next_sibits pair verified {len(KERNEL)//4} words at {BASE:#x}")
