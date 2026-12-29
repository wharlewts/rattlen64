"""Independently pin every linked dispatcher, delay slot, timed word and pad."""
from pathlib import Path
import re
import struct

from ip2_kernel import BASE, check

FIRST = 0x80001000
END = 0x80004000
CLEAR = [0x34090555, 0xAD89000C, 0x34090008, 0xAD090010]
LATE = [0]*48 + [
    0x8D8A0008, 0x8D8B000C, 0, 0x400D6800, 0x314A0001, 0x316B003F,
    0x31AD0400, 0x000A5180, 0x000D68C2, 0x014B5025, 0x014D5025,
]


def dispatcher():
    return [
        0x27BDFFE0, 0xFFB00000, 0xFFB10008, 0xFFB20010, 0xFFBF0018,
        0x3C08A404, 0x3C0CA430, 0x40096000, 0x8D0A0010, 0x31290007,
        0x1520005E, 0x314A0001, 0x1140005C, 0, 0x00809025, 0x24840008,
        0x3C108000, 0x36101000, 0x34110018,
        # Baseline and write for SP ACK, then MI mask disable.
        0x25030010, 0x340E0008, 0x0C000213, 0x26050000,
        0x25030010, 0x340E0008, 0x0C000213, 0x26050100,
        0x2583000C, 0x340E0001, 0x0C000213, 0x26050000,
        0x2583000C, 0x340E0001, 0x0C000213, 0x26050100,
        0x2631FFFF, 0x1620FFEE, 0x26100200, 0x3C094452, 0x35294E31, 0xAE490000,
        *CLEAR, *LATE, 0xAE4A0004, 0xDFB00000, 0xDFB10008, 0xDFB20010,
        0xDFBF0018, 0x03E00008, 0x27BD0020,
        # Per-trial setup, cache fills and strict precondition.
        0x03E0C825, *CLEAR, 0x34090010, 0xAD090010, 0x34090556, 0xAD89000C,
        *(0xBCB40000 + i for i in range(0, 256, 32)), 15, *LATE,
        0x394A00C1, 0x1540FF6B, 0, 0x00A0F809, 0x340F003F, *LATE,
        # Pack overflow, readback, Count difference, IP2 and controls.
        0x30E70400, 0x00073882, 0x31EF003F, 0x000F7A80, 0x00024C02,
        0x0009482B, 0x00094A40, 0x00021400, 0x00491025, 0x004F1025,
        0x00471025, 0x004A1025, 0xAC820000, 0x03200008, 0x24840004,
    ]


def kernel():
    words = dispatcher()
    words.extend([0]*((FIRST - BASE)//4 - len(words)))
    for gap in (0, 4, 8, 12, 16, 32):
        for load in (0, 0x8D8F0008, 0x8D8F000C, 0x8D0F0010):
            for store in (0, 0xAC6E0000):
                lane = [0x40064800, 0, 0, store, *([0]*gap), load, 0, 0x40076800, 0,
                        0x40024800, 0, 0x03E00008, 0x00461023]
                words.extend(lane + [0]*(64 - len(lane)))
    return struct.pack(f">{(END-BASE)//4}I", *words)


KERNEL = kernel()


def check_image(disassembly, rom):
    address = check("drain", END, KERNEL, disassembly, rom)
    # objdump elides long runs of zero words. Verify all omitted words
    # against the image above and require every nonzero instruction here.
    found = set()
    lines = re.findall(r"^([0-9a-f]{8}):[ \t]+([0-9a-f]{8})\b", disassembly, re.M)
    for location, code in lines:
        pc = int(location, 16)
        if BASE <= pc < END:
            if pc % 4 or pc in found or struct.unpack_from(">I", KERNEL, pc-BASE)[0] != int(code, 16):
                raise ValueError(f"wrong drain disassembly at {pc:#x}")
            found.add(pc)
    for i, (word,) in enumerate(struct.iter_unpack(">I", KERNEL)):
        if word and BASE + 4*i not in found:
            raise ValueError("missing linked drain instruction")
    return address


def verify(directory):
    images = []
    for suffix in ("", "-silent"):
        path = Path(directory) / ("next_drain" + suffix)
        rom = path.with_suffix(".z64").read_bytes()
        if len(rom) != 0x101000 or rom[:4] != bytes.fromhex("80371240"):
            raise ValueError("wrong synthetic image")
        check_image(path.with_suffix(".dis").read_text(), rom)
        images.append(rom)
    if images[0] == images[1]:
        raise ValueError("duplicate observer variants")
    return images
