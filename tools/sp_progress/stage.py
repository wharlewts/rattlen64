"""Make a disposable C1 observer. The source checkout stays unchanged."""
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from tools.save_trace.stage import edit
from tools.boot_trace.prepare import insert


def observe(src):
    lib, mem, rsp = (src / f"{name}.rt" for name in ("lib", "mem", "rsp_ops"))
    insert(lib, "pub struct N64 {", """
    pub events: Vec<u32>,
    pub dpc_cpu: u64,
    pub dpc_rsp: u64,
    pub use_word: u32,
    pub use_addr: u32,
    pub use_rs: u64,
    pub use_rt: u64,
    pub watching: bool,""")
    insert(lib, "            decoded_word: 0,", """
            events: Vec::new(), dpc_cpu: 0, dpc_rsp: 0, use_word: 0, use_addr: 0,
            use_rs: 0, use_rt: 0, watching: false,""")
    insert(lib, "        exec_word(self, word, cur_pc, was_ds);", """        if self.watching {
            self.use_word = word;
            self.use_rs = self.cpu.read_gpr((word >> 21) & 31);
            self.use_rt = self.cpu.read_gpr((word >> 16) & 31);
        }
""", before=True)
    with lib.open("a") as stream:
        stream.write((HERE / "observe.rt").read_text())
    insert(mem, "            (true, t)\n", "            if n64.watching { n64.use_addr = t.phys; }\n", before=True)
    insert(mem, "        n64.sp_task_count = n64.sp_task_count.wrapping_add(1);\n        sync_bus_to_rsp(n64);",
           "\n        n64.snapshot_task();")
    anchor = "rdp_read_mmio_n64(n64, aligned & 0x1F)"
    edit(mem, anchor, f"""let sample = {anchor};
            n64.dpc_cpu = n64.dpc_cpu.wrapping_add(1);
            if n64.dpc_cpu <= 64 {{ n64.sp_event(1, 0, aligned & 31, sample); }}
            sample""")
    insert(mem, "    if region == 0x1 {\n        rdp_write_mmio_n64", """    if region == 1 {
        n64.sp_event(2, 0, aligned & 31, val);
    } else if region == 5 && (aligned & 31) <= 4 {
        n64.sp_event(3, 0, aligned & 31, val);
    } else if aligned == 0x0404_0008 || aligned == 0x0404_000C {
        n64.sp_event(4, 0, aligned & 31, val);
    }
""", before=True)
    observe_rsp(rsp)


def observe_rsp(rsp):
    insert(rsp, "    let insn = n64.rsp.read_imem_u32(n64.rsp.pc as u32);", """
    let fetch_pc = n64.rsp.pc as u32;
    let index = ((insn >> 11) & 15) as usize;
    if insn >> 21 == 0x200 && index >= 8 {
        n64.dpc_rsp = n64.dpc_rsp.wrapping_add(1);
        let sample = n64.rsp.cop0[index];
        if n64.dpc_rsp <= 64 { n64.sp_event(5, fetch_pc, index as u32, sample); }
    }""")
    insert(rsp, "        handle_rsp_cop0_write(n64);", """        let reg = n64.rsp.cop0_write_reg as u32;
        let val = n64.rsp.cop0_write_val;
        if reg >= 8 { n64.sp_event(6, fetch_pc, reg, val); }
        if reg == 2 || reg == 3 { n64.sp_event(7, fetch_pc, reg, val); }
""", before=True)
    insert(rsp, "    if n64.rsp.halted {\n        sync_rsp_to_bus(n64);",
           "\n        let status = n64.bus.sp.status;\n        n64.sp_event(8, fetch_pc, status, is_break as u32);")


def copy_sources(out):
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("use a fresh directory outside the repository")
    out.mkdir(mode=0o700)
    for origin in (ROOT / "crates", ROOT / "tools/rom_runner"):
        for path in sorted(origin.rglob("*")):
            if not path.is_file() or path.is_symlink() or "target" in path.relative_to(ROOT).parts:
                continue
            if path.suffix not in {".rt", ".antt"} and path.name not in {"Rattle.json", "maraca.toml"}:
                continue
            dest = out / path.relative_to(ROOT)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dest)


def stage(out):
    copy_sources(out)
    observe(out / "crates/n64/src")
    host = out / "tools/rom_runner/src/c1.rt"
    insert(host, "struct Monitor {", "\n    until: u64,")
    insert(host, "    let mut m = Monitor {", "\n        until: 0,")
    edit(host, "    n.step();", "    trace_step(n, m, pc, polls);")
    insert(host, '    window(n, &m, "END");', '    println!("READS {} {}", n.dpc_cpu, n.dpc_rsp);\n', before=True)
    with host.open("a") as stream:
        stream.write((HERE / "step.rt").read_text())


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
