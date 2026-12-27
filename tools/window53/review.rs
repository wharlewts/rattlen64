// Tests compiled inside the selected n64 crate by check.py.
use super::*;
use rattlen64_vr4300::Cpu;

fn system() -> N64 {
    let mut config = PowerOn::ntsc_4mb(0xa0000000);
    config.ipl3_copy_bytes = 0;
    config.pipeline_timing = true;
    config.vi_line_period = 0;
    N64::power_on(vec![], config)
}

fn vector_setup() -> Rsp {
    let mut r = Rsp::new();
    r.pipeline_timing = true;
    r.unhalt();
    for i in 0..8 {
        r.vpr[2][i] = 1 + i as u16;
        r.write_dmem_u16(2 * i as u32, 10 + i as u16);
        r.write_dmem_u16(16 + 2 * i as u32, 100 + i as u16);
    }
    r
}

const LQV: u32 = 0xc8022000; // v2 from base r0
const SUM: u32 = 0x4a0200c0; // vs=0, vt=2, vd=3

fn run(r: &mut Rsp, words: &[u32], steps: u32) {
    for (i, w) in words.iter().enumerate() {
        r.write_imem_u32((4 * i) as u32, *w);
    }
    assert_eq!(r.run(steps), steps);
}

#[test]
fn adjacent_load_precedence() {
    for f in [0x1c, 0x10] {
        for gap in 0..=1 {
            let mut r = vector_setup();
            if gap == 0 {
                run(&mut r, &[LQV, LQV + 1, SUM | f], 3);
            } else {
                run(&mut r, &[LQV, 0, LQV + 1, SUM | f], 4);
            }
            for i in 0..8 {
                assert_eq!(r.vpr[2][i], 100 + i as u16);
                assert_eq!(r.acc_lo[i], if f == 0x1c { 1 } else { 100 } + i as u16);
            }
        }
    }
}

#[test]
fn transfer_lookahead() {
    for f in [0x1c, 0x1e, 0x1f, 0x3c, 0x3d, 0x3e] {
        for vd in [2, 3] {
            for next in [0, 0x48010000, 0x48410000] {
                let mut r = vector_setup();
                r.gpr[1] = 99;
                run(&mut r, &[LQV, 0x4a020000 | (vd << 6) | f, next], 2);
                let fresh = f >= 0x3c && vd == 2 && next != 0;
                for i in 0..8 {
                    assert_eq!(r.acc_lo[i], if fresh { 10 } else { 1 } + i as u16);
                }
                assert_eq!(r.vpr[vd as usize], [0; 8]);
                assert_eq!(r.gpr[1], 99);
            }
        }
    }
}

#[test]
fn intervening_no_op() {
    for gap in [0, 0x4a000037, 0x4a00003f, 0x48010000] {
        let mut r = vector_setup();
        run(&mut r, &[LQV, gap, SUM | 0x1c], 3);
        assert_eq!(r.acc_lo[0], if gap == 0 { 1 } else { 10 });
    }
}

fn multiply(a: u32, b: u32, fcsr: u32) -> Cpu {
    let mut cpu = Cpu::new(4);
    cpu.cop0[12] = 0x24000000;
    cpu.fcsr = fcsr;
    cpu.fpr[1] = u64::from(a);
    cpu.fpr[2] = u64::from(b);
    cpu.fpr[3] = 0x5555;
    exec_pure(&mut cpu, 0x460208c2, 0, false);
    cpu
}

#[test]
fn overflow_enable_and_destination() {
    for enable in [0, 0x80, 0x200, 0x280] {
        let fcsr = 0x01000000 | enable;
        let cpu = multiply(0x7f7fffff, 0x40000000, fcsr);
        let flags = 0x14 & !(enable >> 5);
        assert_eq!(cpu.fcsr, fcsr | 0x5000 | flags);
        assert_eq!(cpu.exc_raised, if enable == 0 { 0 } else { 15 });
        assert_eq!(cpu.fpr[3], if enable == 0 { 0x7f800000 } else { 0x5555 });
    }
}

#[test]
fn exact_tiny_product() {
    // 2^-126 times 1/2 is the exactly representable subnormal 2^-127.
    let packed = rattlen64_bits::f32_pack_round_ex(0, 0, 1 << 26, 0, false);
    assert_eq!(packed, (0x400000, 0x3000));
    for fs in [0, 0x01000000] {
        let cpu = multiply(0x00800000, 0x3f000000, fs);
        let expected = if fs == 0 {
            (15, 0x20000, 0x5555)
        } else {
            (0, 0x0100300c, 0)
        };
        assert_eq!((cpu.exc_raised, cpu.fcsr, cpu.fpr[3]), expected);
    }
}

#[test]
fn subnormal_precedes_signaling_nan() {
    let snan = 0x7fc00001;
    for (a, b) in [(1, snan), (snan, 1)] {
        let cpu = multiply(a, b, 0);
        assert_eq!(
            (cpu.exc_raised, cpu.fcsr, cpu.fpr[3]),
            (15, 0x20000, 0x5555)
        );
    }
    let cpu = multiply(snan, 0x3f800000, 0);
    assert_eq!(
        (cpu.exc_raised, cpu.fcsr, cpu.fpr[3]),
        (0, 0x10040, 0x7fbfffff)
    );
}

fn exc(n: &N64) -> u32 {
    (n.cop0.cause >> 2) & 31
}

#[test]
fn width_guard() {
    for user in [false, true] {
        for op in [0x09, 0x19] {
            let mut n = system();
            n.cop0.status = if user { 16 } else { 0 };
            n.cpu.gpr[1] = 9;
            exec_word(&mut n, (op << 26) | 0x10001, 0, false);
            let blocked = user && op == 0x19;
            assert_eq!(exc(&n), if blocked { 10 } else { 0 });
            assert_eq!(n.cpu.gpr[1], if blocked { 9 } else { 1 });
        }
    }
}

#[test]
fn special_trap_holes() {
    for (f, cause) in [
        (0x0b, 10),
        (0x0c, 8),
        (0x0d, 9),
        (0x0e, 10),
        (0x0f, 0),
        (0x30, 13),
        (0x31, 13),
        (0x32, 0),
        (0x33, 0),
        (0x34, 13),
        (0x35, 10),
        (0x36, 0),
        (0x37, 10),
    ] {
        let mut c = Cpu::new(4);
        exec_pure(&mut c, f, 0, false);
        assert_eq!(c.exc_raised, cause);
    }
}

#[test]
fn regimm_holes() {
    for rt in 0..32 {
        let mut c = Cpu::new(4);
        exec_pure(&mut c, 0x04000000 | (rt << 16), 0, false);
        let expected = match rt {
            0..=3 | 10 | 11 | 14 | 16..=19 => 0,
            8 | 9 | 12 => 13,
            _ => 10,
        };
        assert_eq!(c.exc_raised, expected, "rt={rt}");
    }
}

#[test]
fn delay_slot_cascade() {
    let mut n = system();
    n.power_on.pipeline_timing = false;
    n.cop0.status = 0;
    n.cpu.branch_pc = 0x1004;
    exec_word(&mut n, 0x34, 0x2000, true);
    assert_eq!(exc(&n), 13);
    assert_eq!(n.cop0.epc, 0x1004);
    assert_ne!(n.cop0.cause >> 31, 0);
    assert_eq!(n.cpu.cop0[14], 0x1ffc);
}

#[test]
fn nested_trap_bd() {
    for old_bd in [0, 1] {
        let mut c = Cpu::new(4);
        c.cop0[12] = 2;
        c.cop0[13] = old_bd << 31;
        c.cop0[14] = 0xabcdef;
        exec_pure(&mut c, 0x34, 0x100, old_bd == 0);
        assert_eq!(c.cop0[14], 0xabcdef);
        assert_eq!(c.cop0[13], (old_bd << 31) | (13 << 2));
    }
}

#[test]
fn unsigned_negative_immediate() {
    for val in [65534, 65535, 65536, u64::MAX] {
        let mut c = Cpu::new(4);
        c.gpr[1] = val;
        exec_pure(&mut c, 0x042bffff, 0x100, true);
        assert_eq!(c.exc_raised, if val < u64::MAX { 13 } else { 0 });
        if val < u64::MAX {
            assert_eq!(c.cop0[14], 0xfc);
        }
    }
}

fn timed_load(n: &mut N64, phys: u32, op: u32, phase: u64, half: bool) -> u64 {
    n.cycles = phase;
    n.cop0.count = 100;
    n.cop0.count_half = half;
    n.cop0.compare = 200;
    n.cop0.count_write_clocks = 0;
    n.cop0.compare_write_clocks = 0;
    n.cpu.gpr[1] = 0xffffffffa0000000 | u64::from(phys);
    mem::exec_load_n64(n, (op << 26) | 0x00220000, 0, false);
    assert_eq!(exc(n), 0);
    let delay = n.cycles - phase;
    let ticks = delay + u64::from(half);
    assert_eq!(u64::from(n.cop0.count), 100 + ticks / 2);
    assert_eq!(n.cop0.count_half, ticks % 2 == 1);
    delay
}

#[test]
fn vi_dp_phase() {
    let mut n = system();
    for phase in 0..3 {
        for half in [false, true] {
            for (phys, base) in [(0x04100000, 0), (0x04400000, 21)] {
                assert_eq!(
                    timed_load(&mut n, phys, 0x23, phase, half),
                    base + u64::from(phase == 1)
                );
            }
        }
    }
}

#[test]
fn vi_width() {
    let mut n = system();
    for phase in 0..3 {
        for op in [0x24, 0x25, 0x23, 0x37] {
            let delay = timed_load(&mut n, 0x04400000, op, phase, false);
            let words = if op == 0x37 { 2 } else { 1 };
            assert_eq!(delay, 21 * words + u64::from(phase == 1));
        }
    }
}

#[test]
fn cartridge_latch() {
    let mut n = system();
    n.bus.pi.bsd_dom1_lat = 0;
    n.bus.pi.bsd_dom1_pwd = 0;
    n.bus.pi.bsd_dom1_rls = 0;
    n.bus.pi.status |= 2;
    n.bus.pi.io_latch = 0x12345678;
    n.bus.pi.io_busy_ticks = 1;
    assert_eq!(timed_load(&mut n, 0x10000000, 0x23, 0, false), 0);
    assert_eq!(n.cpu.gpr[2], 0x12345678);
    assert_eq!(n.bus.pi.status & 2, 0);
    assert_eq!(timed_load(&mut n, 0x10000000, 0x23, 0, false), 47);
}

#[test]
fn halted_clock() {
    let mut n = system();
    assert!(n.rsp.halted);
    n.rdp.clock = 7;
    for phase in 0..3 {
        n.cycles = phase;
        rsp_ops::tick_rcp(&mut n);
        assert_eq!(n.rdp.clock, if phase == 2 { 9 } else { 8 });
        assert_eq!(n.rsp.cop0[12], n.rdp.clock);
        assert_eq!(n.rsp.pc, 0);
    }
}

#[test]
fn single_step_samples_before_issue() {
    for active in [false, true] {
        let mut n = system();
        n.rsp.unhalt();
        n.rsp.cop0[4] = if active { 32 } else { 0 };
        n.rsp.gpr[1] = if active { 32 } else { 64 };
        n.rsp.write_imem_u32(0, 0x40812000); // MTC0 r1, SP_STATUS
        rsp_ops::step_rsp_n64(&mut n);
        assert_eq!(n.rsp.halted, active);
        assert!(!n.rsp.broke);
        assert_eq!(n.rsp.cop0[4] & 32 != 0, !active);
        rsp_ops::step_rsp_n64(&mut n);
        assert!(n.rsp.halted);
        assert_eq!(n.rsp.pc, if active { 4 } else { 8 });
    }
}

#[test]
fn sp_live_row_wrap() {
    for (reg, second) in [(8, false), (0x1000, true)] {
        let mut n = system();
        n.rsp.unhalt();
        n.rsp.dmem[..16].fill(0x5a);
        n.bus.rdram[..8].fill(0xa5);
        n.bus.sp.dram_addr = 0x00fffff8;
        n.bus.sp.mem_addr = 0;
        n.rsp.gpr[1] = reg;
        n.rsp.write_imem_u32(0, 0x40811800); // MTC0 r1, SP_WR_LEN
        rsp_ops::step_rsp_n64(&mut n);
        assert_eq!(&n.bus.rdram[..8], &[if second { 0x5a } else { 0xa5 }; 8]);
        assert_eq!(n.dma_log.any_overlaps(0, 8), second);
        assert_eq!(n.dma_log.total_bytes_written, 16);
        assert_eq!(n.dma_log.entries.len(), if second { 2 } else { 1 });
    }
}

#[test]
fn delay_slot_guest_steps() {
    let mut n = system();
    n.power_on.pipeline_timing = false;
    n.cop0.status = 0;
    let base = n.cpu.pc;
    n.bus.write_u32(0, 0x08000008); // J to +32
    n.bus.write_u32(4, 0x08000010); // J to +64 in delay slot
    n.bus.write_u32(32, 0x34); // TEQ zero, zero in second delay slot
    n.step();
    assert_eq!((n.cpu.pc, n.cpu.next_pc), (base + 4, base + 32));
    n.step();
    assert_eq!((n.cpu.pc, n.cpu.next_pc), (base + 32, base + 64));
    n.step();
    assert_eq!(exc(&n), 13);
    assert_eq!(n.cop0.cause >> 31, 1);
    assert_eq!(n.cop0.epc, base + 4);
    assert_eq!(n.cpu.cop0[14], base + 28);
    exec_cop0_n64(&mut n, 0x42000018, 0, false);
    assert_eq!(n.cpu.pc, base + 4);
}

fn sp_command(n: &mut N64, offset: u32, value: u32) {
    n.cpu.gpr[1] = 0xffffffffa4040000;
    n.cpu.gpr[2] = u64::from(value);
    mem::exec_store_n64(n, 0xac220000 | offset, 0, false);
    assert_eq!(exc(n), 0);
}

#[test]
fn pending_sp_target_across_dma() {
    for command in [0, 8, 12] {
        let mut n = system();
        n.power_on.pipeline_timing = false;
        n.rsp.unhalt();
        n.rsp.write_imem_u32(0, 0x08000008); // J 32
        n.rsp.write_imem_u32(4, 0x24010001); // ADDIU r1,zero,1
        n.rsp.write_imem_u32(8, 0x24020002);
        n.rsp.write_imem_u32(32, 0x24020003);
        rsp_ops::step_rsp_n64(&mut n);
        assert_eq!((n.rsp.pc, n.rsp.next_pc), (4, 32));
        n.bus.sp.mem_addr = 0;
        n.bus.sp.dram_addr = 0;
        if command != 0 {
            sp_command(&mut n, command, 7);
        }
        rsp_ops::step_rsp_n64(&mut n);
        rsp_ops::step_rsp_n64(&mut n);
        assert_eq!(n.rsp.gpr[1], 1);
        assert_eq!(n.rsp.gpr[2], 3, "command={command}");
    }
}

#[test]
fn simultaneous_cpu_halt_and_single_step() {
    let mut n = system();
    n.power_on.pipeline_timing = false;
    n.rsp.unhalt();
    rsp_ops::sync_rsp_regs_to_bus(&mut n);
    sp_command(&mut n, 16, 0x42);
    assert!(n.rsp.halted);
    assert_eq!(n.bus.sp.status & 0x21, 0x21);
}

// A lane oracle expressed as groups of adjacent source elements.
fn broadcast_lane(element: usize, lane: usize) -> usize {
    let group = match element {
        0 | 1 => 1,
        2 | 3 => 2,
        4..=7 => 4,
        _ => 8,
    };
    lane / group * group + element % group
}

#[test]
fn forwarding_matrix() {
    for f in [0x1c, 0x1e, 0x1f, 0x3c, 0x3d, 0x3e] {
        for gap in 0usize..=4 {
            for vd in [2, 3] {
                for next in [0, 0x48010000, 0x48410000] {
                    for e in 0..16 {
                        let mut r = vector_setup();
                        r.vpr[0] = [65530; 8];
                        r.vco = 0x3344;
                        r.vcc = 0x7788;
                        r.vce = 0x99;
                        r.acc_hi = [1; 8];
                        r.acc_mid = [2; 8];
                        let mut words = [0; 7];
                        words[0] = LQV;
                        words[gap + 1] = 0x4a020000 | (e << 21) | (vd << 6) | f;
                        words[gap + 2] = next;
                        run(&mut r, &words, gap as u32 + 2);
                        // At most three issue slots of history. With a following
                        // transfer, the 3C–3E family retains the early operand
                        // only for the immediately preceding unaliased VT load.
                        let old = if next != 0 && f >= 0x3c {
                            gap == 0 && vd != 2
                        } else {
                            gap < 3
                        };
                        let base = if old { 1 } else { 10 };
                        for lane in 0..8 {
                            let element = broadcast_lane(e as usize, lane);
                            let sum = (65530 + base + element) % 65536;
                            assert_eq!(r.acc_lo[lane], sum as u16);
                        }
                        assert_eq!(r.vpr[vd as usize], [0; 8]);
                        assert_eq!((r.vco, r.vcc, r.vce), (0x3344, 0x7788, 0x99));
                        assert_eq!((r.acc_hi, r.acc_mid), ([1; 8], [2; 8]));
                    }
                }
            }
        }
    }
}

// Independent result calculation for exact products of normalized powers of two.
// Tiny flags and flush are the model's path-specific behavior.
fn power_product(exp: i32, negative: bool, mode: u32, flush: bool) -> (u32, u32) {
    let outward = mode == if negative { 3 } else { 2 };
    let (bits, flags) = match exp {
        128.. => (
            if mode == 0 || outward {
                0x7f800000
            } else {
                0x7f7fffff
            },
            0x5000,
        ),
        -126..=127 => (((exp + 127) as u32) << 23, 0),
        _ if flush => (if outward { 0x800000 } else { 0 }, 0x3000),
        -149..=-127 => (1 << (exp + 149), 0x3000),
        _ => (u32::from(outward), 0x3000),
    };
    (bits | u32::from(negative) << 31, flags)
}

#[test]
fn power_products() {
    for a in 1u32..255 {
        for b in 1u32..255 {
            for sign in [false, true] {
                for rm in 0..4 {
                    for fs in [false, true] {
                        let x = u32::from(sign) << 31 | a << 23;
                        let y = b << 23;
                        let expected = power_product((a + b) as i32 - 254, sign, rm, fs);
                        let actual = rattlen64_bits::f32_mul_ex(x, y, rm, fs);
                        assert_eq!(actual, expected, "a={a} b={b} sign={sign} rm={rm} fs={fs}");
                    }
                }
            }
        }
    }
}

#[test]
fn combined_halt_commands() {
    let mut n = system();
    n.power_on.pipeline_timing = false;
    // Single step, interrupt-on-break and eight software signals.
    let flags = 0x7fe0;
    for i in 0..10 {
        let bit = 1 << (5 + i);
        for command in 0..4 {
            for old in [0, flags] {
                n.rsp.unhalt();
                n.rsp.cop0[4] = old;
                rsp_ops::sync_rsp_regs_to_bus(&mut n);
                sp_command(&mut n, 16, 2 | (command << (5 + 2 * i)));
                let status = 1 | match command {
                    1 => old & !bit,
                    2 => old | bit,
                    _ => old,
                };
                assert_eq!(n.bus.sp.status, status);
                assert_eq!(n.rsp.cop0[4], status);
            }
        }
    }
}
