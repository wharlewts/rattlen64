"""Pin six static images to the linked next_repeat schedule with a relocated JR."""
import argparse
from pathlib import Path
import struct

from check_repeat import END, KERNEL as ORIGINAL
from ip2_kernel import BASE, check


class Checker:
    def __init__(self, pad):
        if pad not in (0, 1, 2):
            raise ValueError("invalid pre-JR NOP count")
        words = list(struct.unpack(f">{len(ORIGINAL)//4}I", ORIGINAL))
        words[8:10] = [0x3C0F414C, 0x35EF4E30 + pad]
        for slot in range(40):
            words[19 + slot * 6] += pad * 4
        jr = (0x8000178C - BASE) // 4
        words[jr:jr+3] = [0] * pad + [0x02000008] + [0] * (2 - pad)
        self.KERNEL = struct.pack(f">{len(words)}I", *words)

    def check_image(self, disassembly, rom):
        return check("align", END, self.KERNEL, disassembly, rom)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", type=Path)
    args = parser.parse_args()
    for p in range(3):
        for suffix in ("", "-silent"):
            prefix = args.images / f"next_align{p}{suffix}"
            Checker(p).check_image(prefix.with_suffix(".dis").read_text(),
                                   prefix.with_suffix(".z64").read_bytes())
    print("All three alignment pairs verified")
