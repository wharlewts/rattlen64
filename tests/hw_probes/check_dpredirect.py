"""Pin the active list, pause, redirect, release and two interrupt observations."""
from pathlib import Path
import struct
import sys

from check_dpgrid import Checker as Linked
import check_terminal as base

HERE = Path(__file__).resolve().parent
GROUPS = tuple(f"next_dpredirect{i}" for i in range(4))
HEADERS = (3450,3460,3470,3480)
# https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
INTERVENTION = """4:  addiu   $a3, $a3, -1
    bne     $a3, $zero, 4b
    nop
    sw      $v1, 12($t0)
    observe 8
    andi    $t9, $t9, 0x777
    sw      $t9, 4($a1)
    addiu   $t6, $t4, {delta}
    sw      $t6, {offset}($t0)
    sw      $t4, 4($t0)
    observe 20
    ori     $t6, $zero, 4
    sw      $t6, 12($t0)
    lw      $t7, 8($t0)
    sw      $t7, 32($a1)
    lw      $t6, 12($t0)
    nop
    andi    $t6, $t6, 0x777
    sw      $t6, 36($a1)
    nop
    ori     $t6, $zero, 0x4000
    nop
    /* One I-cache line. Preserve timeout as zero in slot 10. */
4:  lw      $t7, 8($t1)
    beq     $t6, $zero, 5f
    andi    $t7, $t7, 32
    beq     $t7, $zero, 4b
    addiu   $t6, $t6, -1
5:  sw      $t5, 0($t1)
    lw      $t8, 8($t1)
    nop
    andi    $t8, $t8, 32
    sw      $t7, 40($a1)
    sw      $t8, 44($a1)
    observe 48
    ori     $t6, $zero, 1024
4:  addiu   $t6, $t6, -1
    bne     $t6, $zero, 4b
    nop
    compact 60
    lui     $t6, 2
    addiu   $t6, $t6, -1024
"""


def generate(index, kind):
    source = (HERE/"probes"/("next_terminal_main.c" if kind=="main" else "next_terminal_asm.S")).read_text()
    if kind == "main":
        a, b = source.index("#define TRIAL"), source.index("void probe_main")
        source = source[:a]+"""#define TRIAL(end, flag) 0, 0, 2, end, 32, 2, end, 32, end, 0, 32, 0, 0, end, 0, \\
                         0, end, 0, end, 0, end, 0, 32, 0, 0x002e4108, 0, \\
                         0x1357, 0x2468, 0xe9000000, 0xe9000000, 0x369c

"""+source[b:]
        for i in (0,1):
            source = source.replace(str(2620+i),str(HEADERS[index]+i))
        return source.replace("0x002e0270","0x002e00c0").replace("0x002e0230","0x002e00c0").replace("TERMINAL","DPREDIR")
    if kind != "asm":
        raise ValueError("unknown source")
    source = "/* Sync-only redirect. Release before any poll. */\n"+source[source.index("    .section"):]
    a,b = source.index("    /* With a2"), source.index("    poll    $t0, 12, 0x777, 0, 3")
    source = source[:a]+f"""    ori     $a3, $zero, {64 if index>=2 else 1}
    nop
    ori     $v1, $zero, 8
    nop
"""+source[b:]
    a,b = source.index("    /* Rebuild"), source.index("3:  sw")
    source = source[:a]+"""    lui     $t6, 0xe700
    or      $t7, $t2, $zero
    or      $t8, $zero, $zero
    nop
    addiu   $t8, $t8, 23
"""+source[b:]
    a,b = source.index("    sw      $a3, 12($t0)"), source.index("    addiu   $t6, $t6, -3072")
    replacement = INTERVENTION.format(delta=-8 if index%2 else 0, offset=0 if index%2 else 4)
    return source[:a]+replacement+source[source.index("4:", b):]+"\n    nop\n"


class Checker(Linked):
    def __init__(self, index):
        if index not in range(4):
            raise ValueError("unknown redirect arm")
        window = base.WINDOW.copy()
        window[:4] = [0x34070000+(64 if index>=2 else 1),0,0x34030008,0]
        i = window.index(0x2cd80003)
        window[i:i+3] = [0x0000c025,0,0x27180017]
        start = window.index(0xad07000c)
        end = window.index(0x25cef400)+1
        window[start:end] = [
            0x24e7ffff, 0x14e0fffe, 0, 0xad03000c, *base.observe(8), 0x33390777, 0xacb90004,
            0x258efff8 if index%2 else 0x258e0000, 0xad0e0000 if index%2 else 0xad0e0004,
            0xad0c0004, *base.observe(20), 0x340e0004, 0xad0e000c, 0x8d0f0008, 0xacaf0020,
            0x8d0e000c, 0, 0x31ce0777, 0xacae0024, 0, 0x340e4000, 0,
            0x8d2f0008, 0x11c00003, 0x31ef0020, 0x11e0fffc, 0x25ceffff, 0xad2d0000, 0x8d380008, 0,
            0x33180020, 0xacaf0028, 0xacb8002c, *base.observe(48), 0x340e0400, *base.LOOP,
            *base.compact(60), 0x3c0e0002, 0x25cefc00]
        recovery = base.RECOVERY.copy()
        recovery[recovery.index(0x14c0fed8)] += len(base.WINDOW)-len(window)
        words = base.SETUP+window+recovery
        self.KERNEL = struct.pack(f">{len(words)}I", *words)


if __name__ == "__main__":
    if len(sys.argv) == 3:
        print(generate(int(sys.argv[1]),sys.argv[2]))
    else:
        for index, name in enumerate(GROUPS):
            for suffix in ("", "-silent"):
                p = Path(sys.argv[1])/(name+suffix)
                Checker(index).check_image(p.with_suffix(".dis").read_text(),p.with_suffix(".z64").read_bytes())
        print("Eight DP redirect images checked")
