// Pinned source extraction and exact scope in docs/window35-reviews.md.
include!("pinned.rs");

#[test]
fn fields() {
    for low in 0..=65535 {
        for high in [0, 1, 65535] {
            let w = high * 65536 + low;
            let decoded = mips_rd(w) * 2048 + mips_sa(w) * 64 + mips_funct(w);
            assert_eq!(decoded, low);
        }
    }
    for high in 0..=65535 {
        let w = high * 65536;
        assert_eq!(mips_opcode(w) * 1024 + mips_rs(w) * 32 + mips_rt(w), high);
    }
    assert_eq!(mips_rd(65536) | mips_sa(65536) | mips_funct(65536), 0);
    assert_ne!(mips_sa(64), (64 >> 7) & 31);
    assert_ne!(mips_rs(1 << 20), (1 << 20 >> 20) & 31);
}

#[test]
fn dma_lengths() {
    let mut changed = 0;
    for reg in 0..8192 {
        let spec = (reg % 4096 / 8 + 1) * 8;
        assert_eq!(sp_dma_row_len(reg), spec);
        let mutant = (((reg >> 4) & 511) + 1) * 8;
        assert!((8..=4096).contains(&mutant) && mutant % 8 == 0);
        changed += u32::from(mutant != spec);
    }
    assert_eq!(changed, 8176);
}

fn signed_word(x: u32) -> u64 {
    if x < (1 << 31) {
        x as u64
    } else {
        u64::MAX - u64::from(u32::MAX - x)
    }
}

#[test]
fn sign_and_addiu() {
    let mut cpu = Cpu { gpr: [0; 32] };
    for x in [0, 1, 0x7fff_ffff, 0x8000_0000, u32::MAX] {
        assert_eq!(sign_ext32(x), signed_word(x));
        for imm in 0..65536 {
            let addend = if imm < 32768 {
                imm as i64
            } else {
                imm as i64 - 65536
            };
            let low = (x as i64 + addend).rem_euclid(1 << 32) as u32;
            cpu.gpr[1] = signed_word(x);
            cpu.gpr[2] = !signed_word(low);
            exec_imm(&mut cpu, (9 << 26) | (1 << 21) | (2 << 16) | imm, 0, false);
            assert_eq!(cpu.gpr[2], signed_word(low));
            let mutant = u64::from(low);
            assert_eq!(mutant as u32, low);
            assert_eq!(mutant != cpu.gpr[2], low >= 1 << 31);
        }
    }
}

#[test]
fn index() {
    for addr in 0..16384 {
        assert_eq!(dcache_index(addr), (addr / 16 % 512) as usize);
        let mutant = ((addr >> 4) & 255) as usize;
        assert!(mutant < 512);
        assert_eq!(mutant != dcache_index(addr), addr % 8192 >= 4096);
        assert_eq!(dcache_line_base(dcache_tag(addr), mutant), addr / 16 * 16);
    }
}

#[test]
fn command_lengths() {
    let mut changed = 0;
    for op in 0..=u8::MAX {
        let code = u32::from(op % 64);
        let words = match code {
            8..=15 => 4 + 2 * (code % 2) + 8 * (code / 2 % 2 + code / 4 % 2),
            36 | 37 => 2,
            _ => 1,
        };
        assert_eq!(cmd_byte_len(op), 8 * words);
        let mutant = if code == 15 { 160 } else { cmd_byte_len(op) };
        assert!((8..=176).contains(&mutant) && mutant % 8 == 0);
        changed += u32::from(mutant != words * 8);
    }
    assert_eq!(changed, 4);
}

#[test]
fn floating_fields() {
    for sign in 0..=1 {
        for exp in 0..=255 {
            for frac in [0, 1, 0x3fffff, 0x400000, 0x7fffff] {
                let x = (sign * 256 + exp) * 8388608 + frac;
                assert_eq!((f32_sign(x), f32_exp(x), f32_frac(x)), (sign, exp, frac));
                assert_eq!(f32_abs(x), x % (1 << 31));
                assert_eq!(f32_neg(x), x.wrapping_add(1 << 31));
                assert_eq!(f32_is_inf(x), exp == 255 && frac == 0);
                assert_eq!(f32_is_nan(x), exp == 255 && frac != 0);
                assert_eq!(f32_is_snan(x), exp == 255 && frac >= 0x400000);
                assert_eq!(f32_is_zero(x), exp == 0 && frac == 0);
                assert_eq!(f32_is_subnormal(x), exp == 0 && frac != 0);
            }
        }
    }
}

#[test]
fn sticky() {
    for a in (0u32..=65).chain([u32::MAX]) {
        for b in (0u32..=65).chain([u32::MAX]) {
            for x in [0, 1, 2, 3, 1 << 63, u64::MAX] {
                let denom = 1u128 << a.saturating_add(b).min(64);
                let q = u128::from(x) / denom;
                let rem = u128::from(x) % denom;
                let want = if rem != 0 && q % 2 == 0 { q + 1 } else { q };
                assert_eq!(shr_sticky_u64(shr_sticky_u64(x, a), b), want as u64);
            }
        }
    }
}

#[test]
fn clamp() {
    for x in (-65536..=65535).chain([i32::MIN, i32::MAX]) {
        let want = x.clamp(i16::MIN as i32, i16::MAX as i32);
        assert_eq!(clamp_i32_to_i16(x) as i16 as i32, want);
    }
}

#[test]
fn epc() {
    for old in [0, 1, u64::MAX] {
        for pc in [0, 1, 3, 4, 8, u64::MAX] {
            for slot in [true, false] {
                assert_eq!(next_epc_on_exception(true, old, pc, slot), old);
                let delta = if slot { 4 } else { 0 };
                let expected = (u128::from(pc) + (1 << 64) - delta) % (1 << 64);
                assert_eq!(next_epc_on_exception(false, old, pc, slot), expected as u64);
            }
        }
    }
}

#[test]
fn segments() {
    for upper in [0, 1, u32::MAX as u64] {
        for region in 0..8 {
            for offset in [0, 1, (1 << 29) - 1] {
                let low = region * (1 << 29) + offset;
                let expected = if region == 4 || region == 5 {
                    offset
                } else {
                    low
                };
                assert_eq!(kseg_to_phys(upper << 32 | u64::from(low)), expected);
            }
        }
    }
}

#[derive(Default)]
struct Rsp {
    vpr: [[u16; 8]; 32],
    acc_lo: [u16; 8],
    vcc: u16,
    vco: u16,
    vce: u8,
}

#[test]
fn vector_flags() {
    let mut rsp = Rsp::default();
    exec_vabs(&mut rsp, 0, [0xffff; 8], [0x8000; 8]);
    assert_eq!(rsp.acc_lo, [0x8000; 8]);
    assert_eq!(rsp.vpr[0], [0x7fff; 8]);
    for a in [0u16, 1, 32767, 32768, 65535] {
        for b in [0u16, 1, 32767, 32768, 65535] {
            exec_vadd_sub(&mut rsp, 0x15, 1, [a; 8], [b; 8]);
            let flags = if a < b {
                0xffff
            } else if a == b {
                0
            } else {
                0xff00
            };
            assert_eq!(rsp.vco, flags);
            for previous in [0, 255, 0xff00, 0xffff] {
                rsp.vco = previous;
                exec_vcmp_vmrg(&mut rsp, 0x20, 2, [a; 8], [a; 8]);
                assert_eq!(rsp.vcc, if previous == 0xffff { 255 } else { 0 });
                assert_eq!(rsp.vco, 0);
            }
            for extended in [false, true] {
                rsp.vco = 255;
                rsp.vce = if extended { 255 } else { 0 };
                let sum = u32::from(a) + u32::from(b);
                let limit = if extended { 65536 } else { 0 };
                exec_vcl(&mut rsp, 3, [a; 8], [b; 8]);
                assert_eq!(rsp.vcc, if sum <= limit { 255 } else { 0 });
                assert_eq!((rsp.vco, rsp.vce), (0, 0));
            }
        }
    }
}

#[test]
fn icache_reconstruction() {
    for addr in 0..32768 {
        assert_eq!(icache_index(addr), (addr / 32 % 512) as usize);
        for alias in [0, 4096, 8192, 12288] {
            let index = icache_index(addr ^ alias);
            let base = icache_line_base(icache_tag(addr), index);
            assert_eq!(base, addr / 32 * 32);
        }
    }
}

#[test]
fn pi_block() {
    for addr in 0..2048 {
        for remaining in [1u32, 8, 127, 128, 129, 2048] {
            let capacity = 128 - addr % 8;
            let row_remaining = 2048 - addr;
            let expected = remaining.min(capacity).min(row_remaining);
            assert_eq!(pi_next_block_len(remaining, addr, 128), expected);
        }
    }
}

struct Bus {
    rom: [u8; 128],
    rdram: [u8; 2176],
}

#[test]
fn pi_first_copy() {
    let mut bus = Bus {
        rom: std::array::from_fn(|i| i as u8),
        rdram: [255; 2176],
    };
    for addr in (0u32..2048).step_by(2) {
        for rem in 1u32..=129 {
            let off = addr % 8;
            let available = (128 - off).min(2048 - addr);
            let block = rem.min(available);
            let data = block.saturating_sub(off);
            // The final odd request within one byte of the block limit rounds up.
            let expected = data + u32::from(block + off == 127);
            let start = addr as usize;
            let end = start + expected as usize;
            bus.rdram.fill(255);
            assert_eq!(
                pi_copy_cart_block(&mut bus, addr, CART_ROM_START, block, true),
                expected
            );
            assert_eq!(&bus.rdram[start..end], &bus.rom[..expected as usize]);
            assert!(bus.rdram[..start]
                .iter()
                .chain(&bus.rdram[end..])
                .all(|b| *b == 255));
        }
    }
}
