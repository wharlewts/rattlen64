"""Build an isolated host observation of PI transfers. No release changes."""
import argparse
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[2]
BEFORE = """    let cart = n.bus.pi.cart_addr;
    let dram = n.bus.pi.dram_addr;
    let pi = n.pi_dma_count;
"""
AFTER = """    if pi != n.pi_dma_count && cart >= 0x08000000 && cart < 0x10000000 {
        println!("SRAM {} {} {} {} {} {} {} {}", n.cycles, pc, cart, dram,
                 n.bus.pi.rd_len, n.bus.pi.wr_len, n.bus.read_u32(dram), n.bus.pi.cart_addr);
    }
"""


def stage(out, mode):
    out.mkdir(mode=0o700)
    for folder in ("crates", "tools/rom_runner"):
        shutil.copytree(ROOT / folder, out / folder,
                        ignore=shutil.ignore_patterns("target", "__pycache__"))
    host = out / "tools/rom_runner/src/c1.rt"
    text = host.read_text()
    step, boot = "    n.step();\n", "    execute(&mut n, &pads, limit);\n"
    if text.count(step) != 1 or text.count(boot) != 1:
        raise ValueError("changed observation sites")
    change = {"default": "", "zeros": "    n.bus.sram.fill(0);\n",
              "absent": "    n.bus.sram.clear();\n"}[mode]
    host.write_text(text.replace(step, BEFORE + step + AFTER).replace(boot, change + boot))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("mode", choices=("default", "zeros", "absent"))
    args = parser.parse_args()
    stage(args.out, args.mode)
