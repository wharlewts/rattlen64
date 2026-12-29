"""Check the DP boundary kernel and its matched I-cache entry paths."""
from pathlib import Path
import re
import struct
import sys

import check_dpedge as edge
from check_terminal import BASE

GROUPS = ("next_dpprime0", "next_dpprime1")
TARGETS = (0x1440, 0x840)


def generate(arm):
    text = edge.generate(76, "asm")
    before = "    lui     $t0, 0xa410\n    lui     $t1, 0xa430"
    if text.count(before) != 1:
        raise ValueError("probe entry changed")
    text = text.replace(before, "    j probe_terminal_end\n    lui $t0, 0xa410\n.Lprime_return:")
    text += "\n    lui $t6, 0x8000\n"
    for i in range(4):
        text += f"    cache 0x14, {TARGETS[arm]+32*i}($t6)\n"
    return text + "    j .Lprime_return\n    lui $t1, 0xa430\n"


class Checker:
    def __init__(self, arm):
        self.parent = edge.Checker(76)
        self.end = BASE+len(self.parent.KERNEL)
        start = struct.pack(">II", 0x08000000 | ((self.end & 0xfffffff) >> 2), 0x3c08a410)
        after = struct.pack(">7I", 0x3c0e8000, *(0xbdd40000+TARGETS[arm]+i*32 for i in range(4)),
                            0x08000000 | (((BASE+8) & 0xfffffff) >> 2), 0x3c09a430)
        self.KERNEL = start + self.parent.KERNEL[8:] + after

    def check_image(self, dis, rom):
        pos = 0x1000 + BASE - 0x80000400
        if rom[pos:pos+len(self.KERNEL)] != self.KERNEL:
            raise ValueError("incorrect prefill kernel")
        words = [(int(p, 16), int(w, 16)) for p, w in re.findall(
            r"^([0-9a-f]{8}):[ \t]+([0-9a-f]{8})\b", dis, re.M)
            if BASE <= int(p, 16) < BASE+len(self.KERNEL)]
        if words != [(BASE+4*i, w) for i, (w,) in enumerate(struct.iter_unpack(">I", self.KERNEL))]:
            raise ValueError("incorrect linked prefill words")
        for i, (word,) in enumerate(struct.iter_unpack(">I", self.parent.KERNEL[:8])):
            dis = re.sub(rf"^{BASE+4*i:08x}:[ \t]+[0-9a-f]{{8}}\b",
                         f"{BASE+4*i:08x}: {word:08x}", dis, flags=re.M)
        return self.parent.check_image(dis, rom[:pos]+self.parent.KERNEL)


if __name__ == "__main__":
    if len(sys.argv) == 3:
        print(generate(int(sys.argv[1])) if sys.argv[2] == "asm" else edge.generate(76, "main"))
    else:
        for i, group in enumerate(GROUPS):
            for suffix in ("", "-silent"):
                path = Path(sys.argv[1])/(group+suffix)
                Checker(i).check_image(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
        print("All four matched I-cache images checked")
