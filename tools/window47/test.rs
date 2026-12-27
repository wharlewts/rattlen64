#![allow(dead_code, private_interfaces, unused_variables)]
include!("pinned.rs");

#[derive(Default)]
struct Cpu {
    gpr: [u64; 32],
    pc: u64,
    next_pc: u64,
    branch_pc: u64,
    in_delay_slot: bool,
}
#[derive(Default)]
struct Cop {
    count: u32,
    compare: u32,
    status: u32,
    cause: u32,
}
#[derive(Default)]
struct Rsp {
    vpr: [[u16; 8]; 32],
    acc_lo: [u16; 8],
    vco: u16,
    vcc: u16,
}
#[derive(Clone, Copy, Default)]
struct Line {
    tag: u32,
    data: [u8; 16],
}
#[derive(Default)]
struct Cache {
    dcache: [Line; 1],
    wb_count: u64,
    last_wb_valid: bool,
    last_wb_addr: u32,
}
#[derive(Default)]
pub struct Bus {
    sp_dmem: Vec<u8>,
    sp_imem: Vec<u8>,
    rdram: Vec<u8>,
    sp: Sp,
    mi: u32,
}
#[derive(Default)]
struct Sp {
    dram_addr: u32,
    mem_addr: u32,
}
impl Sp {
    fn finish_dma(&mut self, _: u32, _: u32, _: u32) {}
}
const MI_INTR_SP: u32 = 1;
fn mi_raise_intr(_: &mut u32, _: u32) {}

#[test]
fn wrapped_dma() {
    for start in [0, 0xff_fff8] {
        for skip in [0, 8] {
            let mut bus = Bus {
                sp_dmem: (1..=16).collect(),
                rdram: vec![0; 32],
                ..Bus::default()
            };
            bus.sp.dram_addr = start;
            let mut log = DmaLog::new();
            let len = 0x1000 | (skip << 20);
            let old = sp_dma_sp_to_rdram(&mut bus, &mut log, len);
            let second = (start + 8 + skip) % 0x1000000;
            assert_eq!(
                &bus.rdram[second as usize..second as usize + 8],
                &bus.sp_dmem[8..16]
            );
            assert_eq!(old.overlaps(second, 8), start == 0);
            let before = bus.rdram.clone();
            bus.rdram.fill(0);
            let mut now = DmaLog::new();
            let hull = current_dma(&mut bus, &mut now, len);
            assert_eq!(bus.rdram, before);
            assert_eq!(log.entries, now.entries);
            assert_eq!(now.entries.len(), 2);
            assert_eq!(now.entries[1].start, second);
            assert_eq!(now.total_bytes_written, 16);
            assert!(now.any_overlaps(second, 8));
            assert_eq!(
                (hull.start, hull.end),
                (start.min(second), start.max(second) + 8)
            );
            if start == 0 && skip > 0 {
                assert!(!now.any_overlaps(8, 8));
                assert!(hull.overlaps(8, 8));
            }
        }
    }
}

#[test]
fn branch_annul_and_link() {
    let mut cpu = Cpu {
        pc: 0x2000,
        next_pc: 0x4444,
        ..Cpu::default()
    };
    apply_branch(&mut cpu, 0x1004, 1, false, true);
    assert_eq!(
        (cpu.pc, cpu.next_pc, cpu.in_delay_slot),
        (0x2004, 0x2008, false)
    );
    cpu.gpr[1] = 0x1230;
    exec_jr_jalr(&mut cpu, 0x00200809, 0x2000);
    assert_eq!(
        (cpu.next_pc, cpu.gpr[1], cpu.branch_pc, cpu.in_delay_slot),
        (0x1230, 0x2008, 0x2000, true)
    );
}

#[test]
fn compare_wrap_and_interrupt_mask() {
    let mut cop = Cop {
        count: u32::MAX - 1,
        compare: 1,
        status: 1,
        ..Cop::default()
    };
    assert!(!cop.tick_count_by(2));
    assert_eq!((cop.count, cop.cause), (0, 0));
    assert!(cop.tick_count_by(1));
    assert_eq!((cop.count, cop.cause), (1, 32768));
    assert!(!cop.has_pending_interrupt());
    cop.status |= 32768;
    assert!(cop.has_pending_interrupt());
    assert!(!cop.tick_count_by(1));
    assert_eq!(cop.cause, 32768);
}

#[test]
fn repeat_writeback() {
    for count in 0u32..128 {
        let mut cache = Cache::default();
        cache.dcache[0].data = std::array::from_fn(|i| i as u8);
        let mut mem = [255; 128];
        let mut mode = 128 + count;
        dcache_writeback_keep_dirty_mi(&mut cache, &mut mem, 0, &mut mode);
        assert_eq!(mode, count);
        for (i, b) in mem.iter().enumerate() {
            assert_eq!(
                *b,
                if i <= count as usize {
                    8 + (i % 8) as u8
                } else {
                    255
                }
            );
        }
    }
}

#[test]
fn rounding_boundary() {
    for sign in 0..=1 {
        for odd in 0..=1 {
            assert_eq!(round_inc(sign, odd, 1, 0, 0), odd);
        }
        let tie = (0xffffff << 3) + 4;
        assert_eq!(
            f32_pack_round_ex(sign, 254, tie, 0, false),
            ((sign << 31) | 0x7f800000, 0x5000)
        );
        assert_eq!(
            f32_pack_round_ex(sign, 254, tie - 1, 0, false),
            ((sign << 31) | 0x7f7fffff, 0x1000)
        );
    }
}

#[test]
fn hidden_vector_state() {
    let mut rsp = Rsp::default();
    for carry in [0, 1] {
        rsp.vco = carry;
        exec_vadd_sub(&mut rsp, 0x10, 1, [32767; 8], [0; 8]);
        assert_eq!(rsp.vpr[1][0], 32767);
        assert_eq!(rsp.acc_lo[0], 32767 + carry);
        assert_eq!(rsp.vco, 0);
    }
    for flags in [0, 1, 256, 257] {
        rsp.vco = flags;
        exec_vcmp_vmrg(&mut rsp, 0x20, 1, [7; 8], [7; 8]);
        assert_eq!(rsp.vpr[1][0], 7);
        assert_eq!(rsp.vcc, u16::from(flags == 257));
        assert_eq!(rsp.vco, 0);
    }
}

// This is a source-order check. It never executes a CPU or device step.
#[test]
fn step_source_order() {
    let text = include_str!("step.txt");
    let (before, after) = text
        .split_once("if cop0_hazards::pending_interrupt(self)")
        .unwrap();
    assert!(before.contains("sync_mi_irq("));
    let (interrupt, fetch) = after
        .split_once("let word = match translate_vaddr")
        .unwrap();
    let (_, fault) = fetch.split_once("TranslateResult::Fault(err)").unwrap();
    let (fault, normal) = fault.split_once("let next = self.cpu.next_pc").unwrap();
    for early in [interrupt, fault] {
        assert!(early.contains("self.pending_load = 0;"));
        assert!(!early.contains("step_rsp_n64("));
        let (_, tail) = early.split_once("raise_n64_exc(").unwrap();
        let (_, tail) = tail.split_once("tick_timers(self);").unwrap();
        assert!(tail.contains("return;"));
    }
    let (_, rest) = normal.split_once("exec_word(").unwrap();
    let (_, tail) = rest.split_once("step_rsp_n64(self);").unwrap();
    assert!(tail.contains("tick_timers(self);"));
}

type Cop0 = Cop;
struct MiRegs {
    intr: u32,
    mask: u32,
}
#[derive(Default)]
struct Hazards {
    defer_sw: u32,
}
#[derive(Default)]
struct Power {
    pipeline_timing: bool,
}
#[derive(Default)]
struct N64 {
    cop0: Cop,
    cop0_hazards: Hazards,
    power_on: Power,
}

#[test]
fn mi_before_interrupt() {
    for pipeline in [true, false] {
        for old in [0, 1024] {
            for mask in [0, 1] {
                let mut machine = N64::default();
                machine.power_on.pipeline_timing = pipeline;
                machine.cop0.status = 1025;
                machine.cop0.cause = old | 32768;
                let mi = MiRegs { intr: 1, mask };
                let stale = pending_interrupt(&mut machine);
                sync_mi_irq(&mut machine.cop0, &mi);
                assert_eq!(pending_interrupt(&mut machine), mask == 1);
                assert_eq!(machine.cop0.cause, 32768 + mask * 1024);
                assert_eq!(stale, old != 0);
            }
        }
    }
}
