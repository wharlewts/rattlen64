"""Build the boundary variants from the checked terminal kernel."""
from pathlib import Path
import re
import sys

import check_terminal as base

LENGTHS = (76, 75)
def groups(reverse):
    return tuple("next_dpedge"+str(n+100*reverse) for n in LENGTHS)
HERE = Path(__file__).resolve().parent


def generate(index, kind):
    reverse, n = divmod(index, 100)
    if reverse not in (0, 1):
        raise ValueError("unknown order")
    if n not in LENGTHS:
        raise ValueError("unknown DP length")
    if kind == "asm":
        source = (HERE/"probes/next_terminal_asm.S").read_text()
        source = source.replace("use 69", f"use {n-1}").replace("use 77", f"use {n+7}")
        source = source.replace("0x002e0273", f"0x{0x2e0003+8*(n+8):08x}")
        if reverse:
            source = source.replace("only 3 and 2", "only 4 and 1")
            source = source.replace("addiu   $a3, $a2, -2", "addiu   $a3, $a2, -4")
            source = source.replace("sltiu   $a3, $a3, 2", "sltiu   $a3, $a3, -2")
        old = "addiu   $t8, $t8, 69"
        if source.count(old) != 1:
            raise ValueError("missing PipeSync count")
        return source.replace(old, f"addiu   $t8, $t8, {n-1}")
    if kind != "main":
        raise ValueError("unknown build mode")
    source = (HERE/"probes/next_terminal_main.c").read_text()
    if reverse:
        source = re.sub(r"(TRIAL[(]0x[0-9a-f]+, )([04])", lambda m: m[1]+str(4-int(m[2])), source)
    header = 3300+10*LENGTHS.index(n)
    for i in (0, 1):
        source = source.replace(str(2620+i), str(header+i))
    for k in (0, 8):
        source = source.replace(f"0x{0x2e0000+8*(70+k):08x}", f"0x{0x2e0000+8*(n+k):08x}")
    return source


class Checker:
    def __init__(self, n, reverse=False):
        if n not in LENGTHS:
            raise ValueError("unknown DP length")
        old = bytes.fromhex("27180045")
        if base.KERNEL.count(old) != 1:
            raise ValueError("unexpected base kernel")
        self.edits = {base.KERNEL.index(old): 0x27180000 + n-1}
        if reverse:
            pc = base.TRIAL-base.BASE
            self.edits.update({pc: 0x24c7fffc, pc+4: 0x2ce7fffe})
        kernel = bytearray(base.KERNEL)
        for offset, word in self.edits.items():
            kernel[offset:offset+4] = word.to_bytes(4, "big")
        self.KERNEL = bytes(kernel)

    def check_image(self, dis, rom):
        # Verify every altered word before replaying the parent checker.
        restored = bytearray(rom)
        for offset, word in self.edits.items():
            pc = base.BASE+offset
            pos = 0x1000 + pc - 0x80000400
            if restored[pos:pos+4] != word.to_bytes(4, "big"):
                raise ValueError("wrong PipeSync count or FLUSH order")
            original = base.KERNEL[offset:offset+4]
            dis, count = re.subn(rf"^{pc:08x}:[ \t]+{word:08x}\b",
                                 f"{pc:08x}: {original.hex()}", dis, flags=re.M)
            if count != 1:
                raise ValueError("wrong linked DP word")
            restored[pos:pos+4] = original
        return base.check_image(dis, restored)


if __name__ == "__main__":
    if len(sys.argv) == 3:
        print(generate(int(sys.argv[1]), sys.argv[2]))
    else:
        for n, group in zip(LENGTHS*2, groups(False)+groups(True)):
            for suffix in ("", "-silent"):
                p = Path(sys.argv[1])/(group+suffix)
                Checker(n, group in groups(True)).check_image(p.with_suffix(".dis").read_text(), p.with_suffix(".z64").read_bytes())
        print("All eight DP boundary images checked")
