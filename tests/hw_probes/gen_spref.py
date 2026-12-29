"""Insert the handwritten observer into an unused hole in a resident assembly source."""
from pathlib import Path
import sys

PROBES = Path(__file__).resolve().parent / "probes"
PANELS = ("repeat", "swap", "margin", "tail")


def assembly(index):
    if index not in range(16):
        raise ValueError("unknown treatment")
    panel = PANELS[(index % 8)//2]
    src = (PROBES / f"next_{panel}_asm.S").read_text().replace("probe_"+panel, "probe_spref")
    init = "    lui   $a1, 0x8000\n    ori   $a1, $a1, 0x1740"
    sled = "    .org probe_spref + 0x10b0, 0"
    if src.count(init) != 1 or src.count(sled) != 1:
        raise ValueError("resident assembly changed")
    ref = (PROBES / "spref.inc").read_text().replace("DP_OFFSET", "12" if index%2 else "16")
    return src.replace(init, "    jal   .Lreference\n    lui   $a1, 0x8000").replace(sled, ref + sled)


if __name__ == "__main__":
    print(assembly(int(sys.argv[1])), end="")
