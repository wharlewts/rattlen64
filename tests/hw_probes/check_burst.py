"""Check direction, guards, all 31 bounded polls and the ROM data source."""
from pathlib import Path
import re
import struct

from burst import TRIALS
from check_pi import BASE, check_sentinel, poll


def transfer(i, base, dest, source, length, _):
    if base not in (0x272840, 0x2727F8) or dest not in (0, 2, 4, 6):
        raise ValueError("invalid RDRAM test window")
    if source not in (0, 2, 4) or length < 1 or source + length > 16:
        raise ValueError("PI read outside synthetic data")
    out = 4 + 48*i

    def status(offset):
        return [0x31CE0007, 0x01D87025, 0xAC8E0000 | (out + offset)]

    def sample():
        for n in range(-1, 8):
            yield 0x8D6C0000 | (4*n & 0xFFFF)
            yield 0xAC8C0000 | (out + 12 + 4*n)

    clear = [0x340C0002, 0xAD0C0010]
    seed = [0xAD6C0000 | (4*n & 0xFFFF) for n in range(-1, 8)]
    return [
        *clear, *poll(2+3*i, 0), *status(0),
        0x3C0BA027, 0x356B0000 | (base & 0xFFFF), 0x3C0CA5A5, 0x358CA5A5,
        *seed, 0xF, 0x3C0A0027, 0x354A0000 | ((base+dest) & 0xFFFF), 0xAD0A0000,
        0x3C0C1001, 0x358C0000 | source, 0xAD0C0004, 0x340C0000 | (length-1),
        0xAD0C000C, *poll(3+3*i, 16), *status(4), *sample(),
        *clear, *poll(4+3*i, 0), *status(44),
    ]


KERNEL = struct.pack(
    ">967I", 0x3C08A460, 0x3C09A430, 0x3C024252, 0x34425331, 0xAC820000,
    *poll(1), *(w for i, trial in enumerate(TRIALS) for w in transfer(i, *trial)),
    0x03E00008, 0,
)


def check_image(disassembly, rom):
    symbols = re.findall(r"^([0-9a-f]{8}) <(probe_burst(?:_end)?)>:$", disassembly, re.M)
    if symbols != [(f"{BASE:08x}", "probe_burst"), (f"{BASE+len(KERNEL):08x}", "probe_burst_end")]:
        raise ValueError("missing, duplicate or relocated burst kernel")
    offset = 0x1000 + BASE - 0x80000400
    if rom[offset:offset+len(KERNEL)] != KERNEL:
        raise ValueError("burst kernel machine words changed")
    if any(rom[:0x1000]) or len(rom) >= 0x10000:
        check_sentinel(rom)
    return BASE


if __name__ == "__main__":
    for name in ("next_burst", "next_burst-silent"):
        path = Path(__file__).resolve().parent / "build" / name
        rom = path.with_suffix(".z64").read_bytes()
        check_image(path.with_suffix(".dis").read_text(), rom)
        check_sentinel(rom)
    print(f"next_burst pair: {len(KERNEL)//4} words checked at {BASE:#x}, 16 source bytes")
