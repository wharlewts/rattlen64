"""Generate a disposable instrumented build. Never modify the release workspace."""
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def insert(path, anchor, extra, before=False):
    source = path.read_text()
    if source.count(anchor) != 1:
        raise ValueError(f"expected one {anchor!r} in {path.name}")
    path.write_text(source.replace(anchor, extra + anchor if before else anchor + extra))


def observe(src):
    lib, mem, rsp = (src / f"{name}.rt" for name in ("lib", "mem", "rsp_ops"))
    insert(lib, "pub struct N64 {", """
    pub capture_boot: bool,
    pub boot_step: u32,
    pub boot_pc: u32,
    pub boot_log: Vec<u8>,
    pub first_fetch: bool,""")
    insert(lib, "            emux_log: Vec::new(),", """
            capture_boot: false,
            boot_step: 0,
            boot_pc: 0,
            boot_log: Vec::new(),
            first_fetch: true,""")
    with lib.open("a") as out:
        out.write((HERE / "observe.rt").read_text())
    insert(mem, "            n64.rsp.imem[base + 3] = b3;\n        }\n    }",
           "\n    if (aligned & 0x1000) != 0 { n64.boot_event(2, aligned, word); }")
    insert(mem, "        n64.sp_task_count = n64.sp_task_count.wrapping_add(1);",
           "\n        n64.first_fetch = true;")
    insert(mem, "    sync_mi_irq(&mut n64.cop0, &n64.bus.mi);", """
    if aligned == 0x0404_0008 || aligned == 0x0404_000C
        || aligned == 0x0404_0010 || aligned == 0x0408_0000
        || aligned == 0x0460_0008 || aligned == 0x0460_000C {
        n64.boot_event(3, aligned, val);
    }
""", before=True)
    insert(mem, "            let v = vi_read_u32(n64, vaddr, p, cached);\n            n64.cpu.write_gpr(rt, sign_ext32(v));",
           "\n            if p == 0x002F_E1C0 { n64.boot_event(11, p, v); }")
    insert(rsp, "    let insn = n64.rsp.read_imem_u32(n64.rsp.pc as u32);", """
    let fetch_pc = n64.rsp.pc as u32;
    if n64.first_fetch {
        n64.boot_event(4, fetch_pc, insn);
        n64.first_fetch = false;
    }""")
    insert(rsp, "    let _ = n64.rsp.step();", """
    if n64.capture_boot { n64.boot_event(1, fetch_pc, insn); }""")
    insert(rsp, "        handle_rsp_cop0_write(n64);", """
        let reg = n64.rsp.cop0_write_reg;
        let val = n64.rsp.cop0_write_val;
        n64.boot_event(5, reg as u32, val);""")


def prepare(out):
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("use a fresh directory outside the repository")
    out.mkdir(mode=0o700)
    for path in (ROOT / "crates", HERE / "src", HERE / "Rattle.json"):
        for file in sorted(path.rglob("*")) if path.is_dir() else [path]:
            if file.suffix not in {".rt", ".antt"} and file.name not in {"Rattle.json", "maraca.toml"}:
                continue
            if file.is_file() and not file.is_symlink() and "target" not in file.relative_to(ROOT).parts:
                dest = out / file.relative_to(ROOT)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(file, dest)
    observe(out / "crates/n64/src")


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
