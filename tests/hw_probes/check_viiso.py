"""Pin equal-span measurement words to the verified early-width kernel and changes."""
from argparse import ArgumentParser
from pathlib import Path
import re
import struct

from check_viwidth import BASE, LOOP, kernel as width_kernel, wait


def kernel(key):
    if key not in ("160", "240"):
        raise ValueError("unknown nominal span")
    words = list(struct.unpack(">433I", width_kernel("width")))
    # Entry and conservative abort branches now point to the longer epilogue.
    words[60], words[88] = 0x15400156, 0x1580013a
    for i in range(16):
        narrow = i+1 in (2, 4, 5, 7, 10, 12, 13, 15)
        toggle = 0x2ec ^ (108 + 2*int(key))
        words[114 + 6*i] = 0x3bc40000 | (toggle if narrow else 0)
    words[216], words[219] = 0x100000b5, 0x100000b2
    words[220] = 0x34424931 if key == "160" else 0x34424932
    words[321], words[331] = 0x8fae0028, 0x14400042
    prefix = struct.pack(">335I", *words[:335])
    # Derive X increment from H choice. Save it outside the Count loop.
    prefix += struct.pack(">6I", 0x009e5826, 0x000b582b,
                          0x000b5a00 if key == "160" else 0x000b59c0,
                          0x340a0000 + int(key)*1024//640, 0x016a5821, 0xafab0028)
    prefix += wait(516, 3, 0x2f) + bytes.fromhex("ae150004 ae040024 ae0b0030 0000000f")
    prefix += wait(80, 4, 0x20) + struct.pack(">16I", *words[360:376])
    prefix += bytes.fromhex("""
        318803ff 000d4a80 01094025 aec80008 8fae0028 01846026 01ae6826
        014c5025 014d5025 15400005 34020006 34080020 34010001 1000ff63
        00000000 8ee80024 ae1e0024 ae080030
    """)
    return prefix + struct.pack(">44I", *words[389:])


def check_image(key, disassembly, rom):
    labels = re.findall(r"^([0-9a-f]{8}) <(probe_viiso(?:_end)?|viiso_loop)>:$", disassembly, re.M)
    words = kernel(key)
    if [(int(addr, 16), name) for addr, name in labels] != [
            (BASE, "probe_viiso"), (LOOP, "viiso_loop"), (BASE + len(words), "probe_viiso_end")]:
        raise ValueError("missing or moved VI equal-span kernel")
    off = 0x1000 + BASE - 0x80000400
    if rom[off:off+len(words)] != words:
        raise ValueError("VI equal-span instructions changed")
    return BASE


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("span", choices=("160", "240"))
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    for suffix in ("", "-silent"):
        path = args.directory / ("next_viiso" + args.span + suffix)
        check_image(args.span, path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    print(f"{args.span} pair verified {len(kernel(args.span))//4} words, loop at {LOOP:#x}")
