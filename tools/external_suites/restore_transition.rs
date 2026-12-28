// I_synthetic. Full N64 steps in uncached RDRAM. No ROM or controller.
// UNPINNED experiment. https://hack64.net/docs/VR43XX.pdf sections 6 and 7.
use rattlen64_n64::{N64, PowerOn};

const PC: u64 = 0xffff_ffff_a000_1000;
const WRITE: u32 = 0x4088_4800; // mtc0 t0,Count
const DOUBLE: u32 = 0x40a8_4800; // dmtc0 t0,Count
const ACK: u32 = 0x4089_5800; // mtc0 t1,Compare
const CAUSE: u32 = 0x400a_6800; // mfc0 t2,Cause
const BRANCH: u32 = 0x1000_0002; // beq zero,zero,PC+12
const IP7: u32 = 0x8000;

fn machine(pipeline: bool) -> N64 {
    let mut config = PowerOn::ipl3_8mb();
    config.boot_pc = PC;
    config.status_init = 0x2400_0000;
    config.cause_init = 0;
    config.pipeline_timing = pipeline;
    let mut n = N64::power_on(Vec::new(), config);
    n.cpu.gpr[8] = 0x1234_5678_0000_2000;
    n
}

fn issue(n: &mut N64, word: u32) {
    n.bus.write_u32((n.cpu.pc as u32) & 0x1fff_ffff, word);
    n.step();
}

// The ordinary issue tick checks pre-increment equality. The experimental
// sample uses the outgoing value one clock later, just before replacement.
// Both waits include the write clock. Two clocks left at dispatch mean the
// count or comparison is still inhibited when the replacement takes place.
fn one(n: &mut N64, word: u32, target: u32, encoded: u32) -> bool {
    let half = encoded % 2 != 0;
    let start = target.wrapping_add((encoded / 2) % 3).wrapping_sub(1);
    let freeze = (encoded / 6) % 3;
    let inhibit = (encoded / 18) % 3;
    let sticky = encoded >= 54;
    n.cpu.set_pc(PC);
    n.cop0.cause = if sticky { IP7 | 0x200 } else { 0x200 };
    n.cop0.count = start;
    n.cop0.compare = target;
    n.cop0.count_half = half;
    n.cop0.count_write_clocks = freeze;
    n.cop0.compare_write_clocks = inhibit;
    let cycles = n.cycles;
    issue(n, word);
    println!("{} {} {} {} {} {} {} {} {} {} {} {} {}",
        word, target, encoded, n.cycles.wrapping_sub(cycles), n.cpu.pc,
        n.cop0.cause, n.cop0.count, n.cop0.count_half, n.cop0.compare,
        n.cop0.count_write_clocks, n.cop0.compare_write_clocks,
        n.cop0.latch, n.cpu.gpr[8]);
    let first = start == target && freeze == 0 && inhibit == 0;
    let outgoing = start.wrapping_add(if half && freeze == 0 { 1 } else { 0 });
    let second = outgoing == target && freeze < 2 && inhibit < 2;
    let cause = if sticky || first || second { IP7 | 0x200 } else { 0x200 };
    n.cop0.cause == cause && n.cop0.count == 0x2000 && !n.cop0.count_half
        && n.cop0.compare == target && n.cop0.count_write_clocks == 1
        && n.cop0.compare_write_clocks == 0 && n.cop0.latch == n.cpu.gpr[8]
        && n.cycles.wrapping_sub(cycles) == 2 && n.cpu.pc == PC.wrapping_add(4)
}

fn matrix(word: u32) -> u32 {
    let mut n = machine(true);
    let mut failed = 0u32;
    for k in 0u32..4 {
        let target = match k {
            0 => 0u32, 1 => 0x1234, 2 => 0x8000_0000, _ => 0xffff_ffff,
        };
        for i in 0u32..108 {
            if !one(&mut n, word, target, i) {
                failed = failed.wrapping_add(1);
            }
        }
    }
    failed
}

fn ack_before(start: u32, expected: u32) -> bool {
    let mut n = machine(true);
    n.cop0.cause = IP7 | 0x200;
    n.cop0.count = start;
    n.cop0.count_half = true;
    n.cop0.compare = 0;
    n.cpu.gpr[9] = 0;
    issue(&mut n, ACK);
    if n.cop0.cause != 0x200 || n.cop0.compare_write_clocks != 1 {
        return false;
    }
    issue(&mut n, WRITE);
    issue(&mut n, CAUSE);
    n.cpu.gpr[10] == (expected | 0x200) as u64
}

fn ack_after() -> bool {
    let mut n = machine(true);
    n.cop0.count = 0xffff_ffff;
    n.cop0.count_half = true;
    n.cop0.compare = 0;
    n.cpu.gpr[9] = 0;
    issue(&mut n, WRITE);
    if n.cop0.cause != IP7 { return false; }
    issue(&mut n, ACK);
    issue(&mut n, CAUSE);
    n.cpu.gpr[10] == 0 && n.cop0.cause == 0
}

fn delay_slot(word: u32) -> bool {
    let mut n = machine(true);
    n.cop0.count = 0xffff_ffff;
    n.cop0.compare = 0;
    issue(&mut n, BRANCH);
    if !n.cpu.in_delay_slot { return false; }
    issue(&mut n, word);
    if n.cpu.pc != PC.wrapping_add(12) || n.cpu.in_delay_slot { return false; }
    issue(&mut n, CAUSE);
    n.cpu.gpr[10] == IP7 as u64 && n.cop0.count == 0x2000
}

fn interrupt() -> bool {
    let mut n = machine(true);
    n.cop0.count = 0xffff_ffff;
    n.cop0.count_half = true;
    n.cop0.compare = 0;
    n.cop0.status |= 0x8001;
    issue(&mut n, WRITE);
    if n.cop0.status & 2 != 0 || n.cpu.pc != PC.wrapping_add(4) { return false; }
    issue(&mut n, ACK);
    n.cop0.epc == PC.wrapping_add(4) && n.cop0.status & 2 != 0
        && n.cop0.cause == IP7 && n.cpu.pc == 0xffff_ffff_8000_0180
}

// A valid uncached user mapping to the same synthetic instructions.
// CU0 is clear, so the guest reaches the privilege check and cannot write.
fn unusable(slot: bool) -> bool {
    let mut n = machine(true);
    n.cpu.set_pc(0x1000);
    n.cop0.status = 0x10;
    n.cop0.compare = 0x10000;
    n.cop0.latch = 0x5555;
    n.tlb.entries[0].entry_hi = 0;
    n.tlb.entries[0].entry_lo1 = 0x56;
    n.tlb.entries[0].global = true;
    if slot { issue(&mut n, BRANCH); }
    issue(&mut n, WRITE);
    let expected = if slot { 0x8000_002c } else { 0x2c };
    n.cop0.cause == expected && n.cop0.status & 2 != 0 && n.cop0.epc == 0x1000
        && n.cop0.latch == 0x5555 && n.cop0.count_write_clocks == 0 && n.cop0.count < 16
}

fn unchanged() -> bool {
    let mut n = machine(false);
    n.cop0.count = 0;
    n.cop0.compare = 0;
    issue(&mut n, WRITE);
    let legacy = n.cop0.count == 0x2001 && n.cop0.cause == 0;
    n.cop0.count = 0;
    n.cop0.cause = 0;
    n.cop0.count_write_clocks = 0;
    n.cop0.compare_write_clocks = 0;
    n.cop0.write_reg(9, 0x2000);
    let direct = n.cop0.cause == 0;
    let mut bad = machine(true);
    bad.cop0.wired = 32;
    bad.cop0.compare = 0x10000;
    issue(&mut bad, WRITE);
    legacy && direct && bad.cop0.count != 0x2000 && bad.cop0.latch != bad.cpu.gpr[8]
}

fn main() {
    let mt = matrix(WRITE);
    let dmt = matrix(DOUBLE);
    let relatch = ack_before(0xffff_fffe, IP7);
    let inhibit = ack_before(0xffff_ffff, 0);
    let clear = ack_after();
    let branch = delay_slot(WRITE);
    let dbranch = delay_slot(DOUBLE);
    let irq = interrupt();
    let fault = unusable(false) && unusable(true);
    let other = unchanged();
    println!("mt={} dmt={} relatch={} inhibit={} clear={} branch={} dbranch={} irq={} fault={} other={}",
        mt, dmt, relatch, inhibit, clear, branch, dbranch, irq, fault, other);
}
