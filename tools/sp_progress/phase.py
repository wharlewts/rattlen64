"""Compact supplemental SI phase probe, built independently from the ordinary C1 tree."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.sp_progress.stage import copy_sources, edit, insert


def schedule(src):
    lib, ports = src / "lib.rt", src / "ports.rt"
    insert(lib, "pub struct N64 {", """
    pub defer_si: bool,
    pub immediate_si: u64,
    pub queued_si: u64,
    pub rejected_si: u64,""")
    insert(lib, "            decoded_word: 0,", """
            defer_si: false, immediate_si: 0, queued_si: 0, rejected_si: 0,""")
    edit(ports, "    if !n64.power_on.pipeline_timing {\n        finish_si(n64, to_ram, addr);",
         """    if !n64.power_on.pipeline_timing && !n64.defer_si && n64.ports.si_remaining == 0 {
        n64.immediate_si = n64.immediate_si.wrapping_add(1);
        finish_si(n64, to_ram, addr);""")
    insert(ports, "    if n64.ports.si_remaining != 0 {\n        n64.bus.si.status |= 8;",
           "\n        n64.rejected_si = n64.rejected_si.wrapping_add(1);")
    insert(ports, "    n64.ports.si_to_ram = to_ram;",
           "\n    n64.queued_si = n64.queued_si.wrapping_add(1);")
    edit(ports, "fn tick_si(n64: &mut N64)", "pub fn tick_si(n64: &mut N64)")
    insert(lib, "        rsp_ops::tick_rcp(n64);", """
    } else if rsp_ops::rcp_edge(n64.cycles) {
        ports::tick_si(n64);""")


def prepare(out):
    copy_sources(out)
    schedule(out / "crates/n64/src")
    host = out / "tools/rom_runner/src/c1.rt"
    edit(host, "if args.len() != 7 ||", """if args.len() != 8 || (args[7] != "now" && args[7] != "full"
        && args[7] != "early" && args[7] != "late") ||""")
    edit(host, "fn execute(n: &mut N64, pads: &[u8], limit: u64)",
         "fn execute(n: &mut N64, pads: &[u8], limit: u64, mode: &str)")
    edit(host, "execute(&mut n, &pads, limit);", "execute(&mut n, &pads, limit, args[7].as_str());")
    insert(host, "        let vi = n.vi_intr_count;", """
        n.defer_si = mode == "full" || (mode == "early" && vi < 120) || (mode == "late" && vi >= 120);""")
    insert(host, "fn window(n: &N64, m: &Monitor, tag: &str) {", """
    println!("ISSUE {} {} {} {} {}", n.cycles, n.immediate_si, n.queued_si,
             n.rejected_si, n.bus.si.status & 1);""")


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
