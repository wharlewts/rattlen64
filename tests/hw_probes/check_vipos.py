"""Check H_VIDEO constants, loop, waits and recovery in both observers."""
from argparse import ArgumentParser
from pathlib import Path
import re
import struct

from check_viwidth import BASE, LOOP, kernel as width_kernel, wait


def kernel(span):
    if span not in ("160", "240"):
        raise ValueError("unknown position span")
    # Fixed windows given explicitly, independently of the assembler arithmetic.
    if span == "160":
        left, right, tag = 0x006c01ac, 0x01ac02ec, 0x34425031
    else:
        left, right, tag = 0x006c024c, 0x010c02ec, 0x34425032
    baseline = struct.unpack(">433I", width_kernel("width"))
    prefix = list(baseline[:111])
    for i in range(16):
        h = right if i in (1, 3, 4, 6, 9, 11, 12, 14) else left
        pos = 111 + i*6
        prefix += [*baseline[pos:pos+3], 0x3c040000 | h >> 16,
                   0x34840000 | (h & 0xffff), *baseline[pos+4:pos+6]]
    # Sixteen extra immediate loads shorten the gap before the aligned loop.
    end = wait(516, 5, 0x9b) + struct.pack(">3I", 0x3c025649, 0x10000098, tag)
    return struct.pack(">223I", *prefix) + end + bytes(12) + struct.pack(">193I", *baseline[240:])


def check_image(span, disassembly, rom):
    labels = re.findall(r"^([0-9a-f]{8}) <(probe_viwidth(?:_end)?|viwidth_loop)>:$", disassembly, re.M)
    words = kernel(span)
    if [(int(addr, 16), name) for addr, name in labels] != [
            (BASE, "probe_viwidth"), (LOOP, "viwidth_loop"), (BASE + len(words), "probe_viwidth_end")]:
        raise ValueError("missing or relocated VI position kernel")
    off = 0x1000 + BASE - 0x80000400
    if rom[off:off+len(words)] != words:
        raise ValueError("VI position instructions changed")
    return BASE


def load(span, path):
    rom = path.with_suffix(".z64").read_bytes()
    if len(rom) != 0x101000 or rom[:4] != bytes.fromhex("80371240"):
        raise ValueError("wrong offline image format")
    check_image(span, path.with_suffix(".dis").read_text(), rom)
    return rom


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("span", choices=("160", "240"))
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    for suffix in ("", "-silent"):
        load(args.span, args.directory / ("next_vipos" + args.span + suffix))
    print(f"{args.span} pair verified {len(kernel(args.span))//4} words, loop at {LOOP:#x}")
