"""Build an optional bounded KSEG0 operand observer on top of the host probe."""
import json
from pathlib import Path
import sys
if __package__:
    from .stage import stage
else:
    from stage import stage


def focus(out):
    stage(out)
    root = out / "tools/rom_runner"
    manifest = root / "Rattle.json"
    data = json.loads(manifest.read_text())
    data["crates"]["rom_runner"]["deps"].append("rattlen64_cache")
    manifest.write_text(json.dumps(data, indent=2) + "\n")
    host = root / "src/c1.rt"
    text = host.read_text()
    for old, new in [
        ("args.len() != 7", "args.len() != 10"),
        ("    execute(&mut n, &pads, limit);", """    let begin = match args[7].parse::<u64>() { Ok(v) => v, Err(_) => 0 };
    let end = match args[8].parse::<u64>() { Ok(v) => v, Err(_) => 0 };
    let watch = match args[9].parse::<u32>() { Ok(v) => v, Err(_) => 1 };
    if watch >= 0x0080_0000 || watch & 3 != 0 || begin == 0 || end < begin || end.wrapping_sub(begin) > 2_000_000 {
        println!("ROM_ERROR invalid interval");
        return;
    }
    execute(&mut n, &pads, limit, begin, end, watch);"""),
        ("pads: &[u8], limit: u64)", "pads: &[u8], limit: u64, begin: u64, end: u64, watch: u32)"),
        ("    let mut l = Late {", """    let mut value = 0u32;
    let mut memory = 0u32;
    let mut l = Late {"""),
        ("            late_step(n, &mut m, &mut l, pads.len() / 4);", """            let pc = n.cpu.pc;
            let active = n.cycles.wrapping_add(1) >= begin && n.cycles < end;
            if active {
                operands(n);
            }
            late_step(n, &mut m, &mut l, pads.len() / 4);
            let cpu = rattlen64_cache::peek_cpu_u32(&n.cache, &n.bus.rdram, watch);
            let ram = rattlen64_cache::peek_rdram_u32(&n.bus.rdram, watch);
            if n.cycles == 1 || cpu != value || ram != memory {
                println!("WATCH {} {} {} {} {} {}", n.cycles, pc, cpu, ram,
                         n.pi_dma_count, n.si_dma_count);
                value = cpu;
                memory = ram;
            }
            if active && end.wrapping_sub(begin) < 10000 {
                println!("POST {} {} {} {} {} {} {} {}", n.cycles, pc, n.cpu.pc,
                         n.cop0.status, n.cop0.cause, n.cpu.read_gpr(24),
                         n.cpu.read_gpr(29), n.cpu.read_gpr(31));
            }"""),
    ]:
        if text.count(old) != 1:
            raise ValueError("unexpected host")
        text = text.replace(old, new)
    add_operands(host, text)


def add_operands(host, text):
    text = text.replace('    let code = (n.cop0.cause >> 2) & 31;\n    if code != 0 &&',
                        """    let code = (n.cop0.cause >> 2) & 31;
    if code == 15 && status & 2 == 0 && n.cop0.status & 2 != 0 {
        println!("FCSR {} {}", n.cycles, n.cpu.fcsr);
    }
    if code != 0 &&""")
    host.write_text(text + """
// A pre-step preview only. The CPU may vector before executing the preview.
fn operands(n: &N64) {
    let pc = n.cpu.pc;
    if pc < 0xFFFF_FFFF_8000_0000 || pc >= 0xFFFF_FFFF_8080_0000 { return; }
    let phys = (pc as u32) & 0x007F_FFFF;
    let address = if n.cop0.is_reverse_endian() { phys ^ 4 } else { phys };
    let w = if n.cop0.config & 7 == 2 {
        rattlen64_cache::peek_rdram_u32(&n.bus.rdram, address)
    } else {
        rattlen64_cache::peek_icache_u32(&n.cache, &n.bus.rdram, address)
    };
    let rs = (w >> 21) & 31;
    let rt = (w >> 16) & 31;
    let op = w >> 26;
    if op == 17 {
        let fs = ((w >> 11) & 31) as usize;
        println!("COP1 {} {} {} {} {} {} {} {} {} {}", n.cycles.wrapping_add(1),
                 pc, rs, rt, fs, w & 63, n.cpu.fpr[fs], n.cpu.fpr[rt as usize],
                 n.cpu.fcsr, n.cop0.status);
    }
    let jump = op == 3 || (op == 0 && ((w & 63) == 8 || (w & 63) == 9));
    let link = op == 1 && rt >= 16 && rt <= 19;
    if op < 32 && op != 26 && op != 27 && !jump && !link && w != 0x4200_0018 {
        return;
    }
    println!("OP {} {} {} {} {} {} {} {} {} {} {}", n.cycles.wrapping_add(1), pc,
             op, rs, rt, w & 65535, n.cpu.read_gpr(rs), n.cpu.read_gpr(rt),
             n.cpu.read_gpr(29), n.cpu.read_gpr(31), n.cop0.epc);
}
""")


if __name__ == "__main__":
    focus(Path(sys.argv[1]))
