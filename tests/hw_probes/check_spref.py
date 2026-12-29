"""Pin each linked resident kernel and limit treatment changes to three LW offsets."""
from pathlib import Path
import struct
import sys

import check_margin
import check_repeat
import check_swap
import check_tail
from ip2_kernel import BASE, check

GROUPS = tuple("next_spref" + str(i) for i in range(16))
LOADS = (0x80000D24, 0x80000D34, 0x80000D48)


class Checker:
    def __init__(self, index):
        if index not in range(16):
            raise ValueError("bad phase reference")
        panel = (index % 8) // 2
        kernel = bytearray((check_repeat, check_swap, check_margin, check_tail)[panel].KERNEL)
        start = 40 if panel == 1 else 44
        if struct.unpack_from(">II", kernel, start) != (0x3C058000, 0x34A51740):
            raise ValueError("changed prologue")
        struct.pack_into(">II", kernel, start, 0x0C000340, 0x3C058000)
        off = 12 if index % 2 else 16
        words = [0x3C02A410, 0x34A30D20, 0xBC740000, 0xBC740020, 0xBC740040, 15, 0, 0,
                 0x40094800, 0x8C4A0000 | off, 0, 0, 0x400B4800, 0x8C4D0000 | off,
                 0, 0, 0, 0x400E4800, 0x8C4F0000 | off, 0, 0, 0x40184800]
        for i, rt in enumerate((9, 10, 11, 13, 14, 15, 24)):
            words.append(0xAC800000 | (rt << 16) | (484 + i*4))
        words.extend((0x03E00008, 0x34A51740))
        struct.pack_into(f">{len(words)}I", kernel, 0x80000D00-BASE, *words)
        self.KERNEL = bytes(kernel)

    def check_image(self, disassembly, rom):
        return check("spref", check_repeat.END, self.KERNEL, disassembly, rom)


def matched(clock, status):
    differences = {i for i, (a, b) in enumerate(zip(clock, status, strict=True)) if a != b}
    if differences != {pc - 0x80000400 + 3 for pc in LOADS}:
        raise ValueError("mismatched clock/status payloads")


if __name__ == "__main__":
    for suffix in ("", "-silent"):
        for index, group in enumerate(GROUPS):
            path = Path(sys.argv[1]) / (group + suffix)
            rom = path.with_suffix(".z64").read_bytes()
            Checker(index).check_image(path.with_suffix(".dis").read_text(), rom)
            if index % 2:
                matched(prior, rom[4096:])
            prior = rom[4096:]
    print("All 32 phase reference images checked")
