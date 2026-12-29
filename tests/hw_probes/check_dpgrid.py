"""Derive and verify the complete sync-only DP timing kernel."""
from pathlib import Path
import re
import struct
import sys

from check_dpedge import generate as parent_source, Checker as Parent
from check_terminal import BASE, TRIAL


def name(pad):
    return f"next_dpgrid{pad}"


def generate(pad, kind):
    source = parent_source(76, kind)
    if kind == "main":
        return source
    prefix = "    sw      $t4, 4($t0)\n"
    if source.count(prefix) != 1:
        raise ValueError("changed END store")
    source = source.replace(prefix, prefix+"    addiu $zero, $zero, 0\n"*pad)
    for before, after in ((64, 922), (960, 44), (256, 314)):
        old = f"ori     $t6, $zero, {before}\n"
        if source.count(old) != 1:
            raise ValueError("changed trial delay")
        source = source.replace(old, f"ori     $t6, $zero, {after}\n")
    return source+"\n    nop\n"


class Checker:
    def __init__(self, pad):
        if pad not in range(7, 14):
            raise ValueError("unplanned padding")
        words = list(struct.unpack(">335I", Parent(76).KERNEL))
        for pc, old, new in ((0x85c, 64, 922), (0x88c, 960, 44), (0x8bc, 256, 314)):
            i = (pc-0x690)//4
            if words[i] != 0x340e0000+old:
                raise ValueError("missing delay")
            words[i] = 0x340e0000+new
        words[words.index(0x14c0fed8)] -= pad
        i = (0x82c-0x690)//4
        words[i:i] = [0x24000000]*pad
        self.KERNEL = struct.pack(f">{len(words)}I", *words)

    def check_image(self, dis, rom):
        symbols = re.findall(r"^([0-9a-f]{8}) <(probe_terminal(?:_end)?|terminal_trial)>:$", dis, re.M)
        if [(int(pc, 16), n) for pc,n in symbols] != [(BASE, "probe_terminal"), (TRIAL, "terminal_trial"),
                                                       (BASE+len(self.KERNEL), "probe_terminal_end")]:
            raise ValueError("wrong linked trial layout")
        words = [(int(p, 16), int(w, 16)) for p,w in re.findall(
            r"^([0-9a-f]{8}):[ \t]+([0-9a-f]{8})\b", dis, re.M)
            if BASE <= int(p, 16) < BASE+len(self.KERNEL)]
        pos = 0x1000 + BASE-0x80000400
        if rom[pos:pos+len(self.KERNEL)] != self.KERNEL or words != [
                (BASE+4*i, w) for i, (w,) in enumerate(struct.iter_unpack(">I", self.KERNEL))]:
            raise ValueError("wrong linked DP timing kernel")
        return BASE


if __name__ == "__main__":
    if len(sys.argv) == 3:
        print(generate(int(sys.argv[1]), sys.argv[2]))
    else:
        for pad in range(7, 14):
            for suffix in ("", "-silent"):
                p = Path(sys.argv[1])/(name(pad)+suffix)
                Checker(pad).check_image(p.with_suffix(".dis").read_text(), p.with_suffix(".z64").read_bytes())
        print("All fourteen DP timing images checked")
