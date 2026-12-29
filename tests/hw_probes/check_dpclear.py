"""Build the counter intervention at fixed guest addresses and check every linked word."""
from pathlib import Path
import struct
import sys

from check_dpgrid import Checker as Linked
import check_terminal as base

HERE = Path(__file__).resolve().parent
GROUPS = ("next_dpclear0", "next_dpclear1")
HEADERS = (3430, 3440)
# SDK DPC_STATUS write masks and DPC_BUFBUSY / DPC_PIPEBUSY offsets.
# https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
INTERVENTION = """    ori     $t6, $zero, 8
    sw      $t6, 12($t0)
    observe 20
    lw      $t6, 20($t0)
    lw      $t7, 24($t0)
    sw      $t6, 32($a1)
    sw      $t7, 36($a1)
    sw      $a3, 12($t0)
    lw      $t6, 20($t0)
    lw      $t7, 24($t0)
    sw      $t6, 40($a1)
    sw      $t7, 44($a1)
    observe 48
    ori     $t6, $zero, 4
    sw      $t6, 12($t0)
    ori     $t6, $zero, 1024
4:  addiu   $t6, $t6, -1
    bne     $t6, $zero, 4b
    nop
    compact 60
    lui     $t6, 2
    addiu   $t6, $t6, -1088
"""


def generate(index, kind):
    source = (HERE/"probes"/("next_terminal_main.c" if kind=="main" else "next_terminal_asm.S")).read_text()
    if kind == "main":
        a, b = source.index("#define TRIAL"), source.index("void probe_main")
        source = source[:a]+"""#define TRIAL(end, flag) 0, 0, 0, end, 32, 2, end, 32, 0, 0, 0, 0, 2, end, 32, \\
                         32, end, 32, end, 32, end, 0, 32, 0, 0x002e4108, 0, \\
                         0x1357, 0x2468, 0xe9000000, 0xe9000000, 0x369c

"""+source[b:]
        for i in (0, 1):
            source = source.replace(str(2620+i),str(HEADERS[index]+i))
        return source.replace("0x002e0270","0x002e0230").replace("TERMINAL","DPCLEAR")
    if kind != "asm":
        raise ValueError("unknown source")
    source = "/* Sync-only counter test. No FLUSH changes while active. */\n"+source[source.index("    .section"):]
    a, b = source.index("    /* With a2"), source.index("    poll    $t0, 12, 0x777, 0, 3")
    source = source[:a]+f"""    addiu   $a3, $a2, -1
    xori    $a3, $a3, {0 if index else 3}
    sll     $a3, $a3, 7
    nop
"""+source[b:]
    a, b = source.index("    /* Rebuild"), source.index("    addiu   $t8, $t8, 69")
    source = source[:a]+"""    lui     $t6, 0xe700
    or      $t7, $t2, $zero
    or      $t8, $zero, $zero
    nop
"""+source[b:]
    source = source.replace("    sw      $a3, 12($t0)", "    nop")
    a, b = source.index("    observe 20"), source.index("    addiu   $t6, $t6, -3072")
    return source[:a]+INTERVENTION+source[source.index("4:", b):]+"\n    nop\n"


class Checker(Linked):
    def __init__(self, index):
        if index not in range(2):
            raise ValueError("unknown counter order")
        window = base.WINDOW.copy()
        window[:4] = [0x24c7ffff, 0x38e70000+(0 if index else 3), 0x000739c0, 0]
        i = window.index(0x2cd80003)
        window[i:i+2] = [0x0000c025, 0]
        window[window.index(0xad07000c)] = 0
        start = window.index(0x340e0040)+4
        end = window.index(0x25cef400)+1
        window[start:end] = [
            0x340e0008, 0xad0e000c, *base.observe(20),
            0x8d0e0014, 0x8d0f0018, 0xacae0020, 0xacaf0024, 0xad07000c,
            0x8d0e0014, 0x8d0f0018, 0xacae0028, 0xacaf002c, *base.observe(48),
            0x340e0004, 0xad0e000c, 0x340e0400, *base.LOOP, *base.compact(60),
            0x3c0e0002, 0x25cefbc0]
        recovery = base.RECOVERY.copy()
        recovery[recovery.index(0x14c0fed8)] += len(base.WINDOW)-len(window)
        words = base.SETUP+window+recovery
        self.KERNEL = struct.pack(f">{len(words)}I", *words)


if __name__ == "__main__":
    if len(sys.argv) == 3:
        print(generate(int(sys.argv[1]), sys.argv[2]))
    else:
        for index, name in enumerate(GROUPS):
            for suffix in ("", "-silent"):
                p = Path(sys.argv[1])/(name+suffix)
                Checker(index).check_image(p.with_suffix(".dis").read_text(), p.with_suffix(".z64").read_bytes())
        print("Four DP counter images checked")
