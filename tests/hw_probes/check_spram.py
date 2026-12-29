"""Check the linked RDRAM observer against the three fixed DP load offsets."""
from pathlib import Path
import struct
import sys

from check_spref import BASE, Checker as Original

PADDED = tuple(f"next_spram{i}" for i in range(24))
GROUPS = PADDED[:8]
LOADS = (0x80000D28, 0x80000D3C, 0x80000D44)


class Checker(Original):
    def __init__(self, index):
        if index not in range(24):
            raise ValueError("invalid RDRAM observer profile")
        super().__init__(index % 8)
        kernel = bytearray(self.KERNEL)
        off = 12 if index % 2 else 16
        words = [0x3C02A410, 0x34A30D20, 0xBC740000, 0xBC740020, 0xBC740040,
                 15, 0x3C1AA070, 0x8F5B0000, 0x40094800, 0, 0x8C4A0000 | off,
                 0x8F5B0000, 0x400B4800, 0, 0x8F5B0000, 0x8C4D0000 | off,
                 0x400E4800, 0x8C4F0000 | off, 0, 0x8F5B0000, 0x40184800]
        words.extend([0]*(index//8))
        for i, rt in enumerate((9, 10, 11, 13, 14, 15, 24)):
            words.append(0xAC800000 | (rt << 16) | (484 + i*4))
        words.extend((0x03E00008, 0x34A51740))
        words.extend([0]*(32-len(words)))
        struct.pack_into(f">{len(words)}I", kernel, 0x80000D00-BASE, *words)
        self.KERNEL = bytes(kernel)


def matched(clock, status):
    changes = {i for i, (a, b) in enumerate(zip(clock, status, strict=True)) if a != b}
    if changes != {pc - 0x80000400 + 3 for pc in LOADS}:
        raise ValueError("unmatched RDRAM reference payloads")


def padding(original, changed, pad):
    if pad not in (1, 2):
        raise ValueError("invalid pad length")
    start = 0x80000D54 - 0x80000400
    shifted = original[:start] + bytes(pad*4) + original[start:start+36] + original[start+36+pad*4:]
    if changed != shifted:
        raise ValueError("change outside the nine post-observer instructions")


if __name__ == "__main__":
    for suffix in ("", "-silent"):
        records = {}
        for index, group in enumerate(PADDED):
            path = Path(sys.argv[1]) / (group + suffix)
            rom = path.with_suffix(".z64").read_bytes()
            Checker(index).check_image(path.with_suffix(".dis").read_text(), rom)
            if index % 2:
                matched(prior, rom[4096:])
            prior = rom[4096:]
            records[index] = prior
            if index >= 8:
                padding(records[index%8], prior, index//8)
    print("All 48 RDRAM reference images checked")
