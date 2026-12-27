#[unconfined]
fn observe(n64: &mut N64, pc: u32, control: u32, step: usize, comparisons: u32, bad: &mut u32) {
    let a = n64.cpu.gpr[7] as u32;
    if pc == 0x8000_1350 && control == 1 && a == 0xA080_0000 {
        n64.cpu.gpr[16] = 1;
    }
    if pc == 0x8000_143C {
        let expected = 0xA040_0000u32.wrapping_add(comparisons.wrapping_mul(256));
        if a != expected || n64.cpu.gpr[8] != 0 || n64.cpu.gpr[16] != 0
            || n64.cpu.gpr[18] != 0xFFFF_FFFF_FFFF_FFFF
        {
            *bad = (*bad).wrapping_add(1);
        }
        if control == 2 && a == 0xA080_0000 { n64.cpu.gpr[8] = 1; }
    }
    if (a == 0xA07F_FF00 || a == 0xA080_0000 || a == 0xA3EF_FF00)
        && (pc == 0x8000_1350 || pc == 0x8000_1354 || pc == 0x8000_1358
            || pc == 0x8000_143C || pc == 0x8000_1440)
    {
        println!("OBS step={} pc={:08X} address={:08X} s0={:08X} t0={:08X} next={:08X}",
            step, pc, a, n64.cpu.gpr[16] as u32, n64.cpu.gpr[8] as u32, n64.cpu.next_pc as u32);
    }
    if pc == 0x8000_1448 {
        println!("END comparisons={} bad={} advance={:08X}", comparisons, *bad, a);
    }
}
