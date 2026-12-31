"""Prepare a disposable PI/Count observer. Never read a ROM or run a build."""
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[2]
RUNNER = Path("tools/nemu64_runner")
sys.path.insert(0, str(ROOT / "tools/boot_trace"))
try:
    from prepare import insert
finally:
    sys.path.pop(0)


def stage(out):
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("use a fresh directory outside the repository")
    out.mkdir(mode=0o700)
    for folder in (ROOT / "crates", ROOT / RUNNER):
        for path in sorted(folder.rglob("*")):
            rel = path.relative_to(ROOT)
            if path.suffix not in {".rt", ".antt"} and path.name not in {"Rattle.json", "maraca.toml"}:
                continue
            if path.is_file() and "target" not in rel.parts and not path.is_symlink():
                (out / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, out / rel)
    src = out / "crates/n64/src"
    insert(src / "lib.rt", "pub struct N64 {", """
    pub observed_event: u32,
    pub observed_value: u32,
    pub observed_pc: u32,
    pub observed_ram: u32,
    pub observed_cart: u32,""")
    insert(src / "lib.rt", "            pi_dma_count: 0,", """
            observed_event: 0,
            observed_value: 0,
            observed_pc: 0,
            observed_ram: 0,
            observed_cart: 0,""")
    insert(src / "ports.rt", "    n64.ports.pi_length = val;", """
    if to_ram {
        n64.observed_event = 1;
        n64.observed_value = val;
        n64.observed_ram = n64.bus.pi.dram_addr;
        n64.observed_cart = n64.bus.pi.cart_addr;
    }""")
    insert(src / "cop0_ops.rt", "        0x04 | 0x05 => write_cop0_checked(n64, rd, n64.cpu.read_gpr(rt)),"
           "\n        _ => raise_n64_exc(n64, cur_pc, was_ds, ExcCode::ReservedInstruction, 0),\n    }", """
    if (rs == 0 || rs == 1) && rd == 9 && rt != 0 {
        n64.observed_event = 2;
        n64.observed_pc = cur_pc as u32;
        n64.observed_value = n64.cpu.read_gpr(rt) as u32;
    }""")
    insert(out / RUNNER / "src/main.rt", "            n64.step();", """
            if n64.observed_event == 1 {
                eprintln!("PI {} {} {} {}", steps, n64.observed_ram, n64.observed_cart, n64.observed_value);
            } else if n64.observed_event == 2 {
                eprintln!("COUNT {} {} {}", steps, n64.observed_pc, n64.observed_value);
            }
            n64.observed_event = 0;""")


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
