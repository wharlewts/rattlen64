"""Private sensitivity test. Use the existing SI transfer schedule in default stepping."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.sp_progress.stage import edit, insert, stage


def prepare(out):
    stage(out)
    src = out / "crates/n64/src"
    lib, mem, ports = (src / f"{name}.rt" for name in ("lib", "mem", "ports"))
    insert(lib, "pub struct N64 {", """
    pub delayed_si: bool,
    pub scheduler_until: u64,""")
    insert(lib, "            decoded_word: 0,", """
            delayed_si: false, scheduler_until: 0,""")
    insert(lib, "        exec_word(self, word, cur_pc, was_ds);", """
        if word == 0x4200_0018 && self.controller_poll_count < 1024 {
            let sp = self.cpu.read_gpr(29) as u32;
            let ra = self.cpu.read_gpr(31) as u32;
            let resumed = self.cpu.pc as u32;
            self.sp_event(10, resumed, sp, ra);
        }""")
    insert(mem, "    if !t.cached && exec_uncached_special_store(n64, op, p, val) {",
           """    if n64.cycles < n64.scheduler_until && op == 0x2B {
        let ra = n64.cpu.read_gpr(31) as u32;
        n64.sp_event(11, ra, p, val as u32);
    }
""", before=True)
    insert(ports, "    if !n64.power_on.pipeline_timing {\n        finish_si(n64, to_ram, addr);",
           """    let count = n64.si_dma_count;
    if count < 256 {
        let dram = n64.bus.si.dram_addr;
        n64.sp_event(12, to_ram as u32, dram, addr);
    }
    if count == 0 || count == 64 || count == 256 {
        n64.scheduler_until = n64.cycles.wrapping_add(1000000);
    }
""", before=True)
    edit(ports, "    if !n64.power_on.pipeline_timing {\n        finish_si(n64, to_ram, addr);",
         "    if !n64.power_on.pipeline_timing && !n64.delayed_si {\n        finish_si(n64, to_ram, addr);")
    edit(ports, "fn tick_si(n64: &mut N64)", "pub fn tick_si(n64: &mut N64)")
    insert(lib, "        rsp_ops::tick_rcp(n64);", """
    } else if n64.delayed_si && rsp_ops::rcp_edge(n64.cycles) {
        ports::tick_si(n64);""")
    host = out / "tools/rom_runner/src/c1.rt"
    edit(host, "if args.len() != 7 ||", 'if args.len() != 8 || (args[7] != "now" && args[7] != "defer") ||')
    insert(host, "    execute(&mut n, &pads, limit);", """    n.delayed_si = args[7] == "defer";
    println!("SCHEDULE {}", args[7]);
""", before=True)


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
