// Compiled as a private trueN64 example. No cartridge, guest steps or host audio.
use sha2::{Digest, Sha256};
use truen64_core::{Config, Console, N64};

#[cfg(candidate)]
fn seed_renderer(n: &mut N64) {
    let r = &mut n.rdp;
    for (i, b) in r.texture_ram.iter_mut().enumerate() {
        *b = (i.wrapping_mul(13) % 255 + 1) as u8;
    }
    r.tiles = std::array::from_fn(|i| 0x0102_0304_0506_0708 + i as u64);
    r.tile_sizes = std::array::from_fn(|i| 0x0011_2233_4455_6677 - i as u64);
    r.prim_lod_frac = 0x9a;
    r.min_level = 0x12;
    r.key_r = 0x123;
    r.key_gb = 0x456789;
    r.convert_coeffs = 0x0001_2345_6789_abcd;
    for (i, b) in n.bus.rdram_hidden.iter_mut().enumerate() {
        // Each 16-byte block encodes its own index in two-bit chunks.
        *b = (((i / 16) >> (2 * (i % 16))) & 3) as u8;
    }
}

#[cfg(candidate)]
fn check_renderer(n: &N64, base: &N64, stale: bool) {
    let r = &n.rdp;
    let b = &base.rdp;
    assert!(r.texture_ram == b.texture_ram);
    assert_eq!(r.tiles, b.tiles);
    assert_eq!(r.tile_sizes, b.tile_sizes);
    assert_eq!(r.prim_lod_frac, b.prim_lod_frac);
    assert_eq!(r.min_level, b.min_level);
    assert_eq!(r.key_r, b.key_r);
    assert_eq!(r.key_gb, b.key_gb);
    assert_eq!(r.convert_coeffs, b.convert_coeffs);
    assert_eq!(n.bus.rdram_hidden.len(), n.bus.rdram.len() / 2);
    assert_eq!(n.bus.rdram_hidden.len(), base.bus.rdram_hidden.len());
    assert!(
        n.bus
            .rdram_hidden
            .iter()
            .zip(&base.bus.rdram_hidden)
            .all(|(&dst, &src)| dst == if stale { src ^ 3 } else { src }),
        "hidden buffer mismatch"
    );
}

fn check(dst: &mut Console, src: &N64, expected: &[u8], stale: bool) {
    assert!(dst.n64.bus.rdram == src.bus.rdram);
    assert_eq!(dst.n64.rdp.tmem, src.rdp.tmem);
    assert!(dst.n64.bus.sram == src.bus.sram);
    #[cfg(candidate)]
    check_renderer(&dst.n64, src, stale);
    #[cfg(not(candidate))]
    assert!(!stale);
    assert!(dst.save_state().unwrap() == expected);
}

fn exercise(expansion_pak: bool, stale: bool) {
    let cfg = Config {
        expansion_pak,
        ..Config::default()
    };
    let fresh = || Console::power_on(Vec::new(), &cfg);
    let mut base = fresh();
    let mib = if expansion_pak { 8 } else { 4 };
    assert_eq!(base.n64.bus.rdram.len(), mib << 20);
    base.n64.bus.rdram[0] = 0xa1;
    base.n64.bus.rdram[4095] = 0xee;
    *base.n64.bus.rdram.last_mut().unwrap() = 0x71;
    base.n64.bus.sram[3] = 0xd4;
    base.n64.rdp.tmem = 0x7654;
    #[cfg(candidate)]
    seed_renderer(&mut base.n64);

    let state = base.save_state().unwrap();
    let mut decoded = fresh();
    let mut wrong_pin = state.clone();
    wrong_pin[8] ^= 1; // First byte of the pin digest after TRUEN64 and version.
    assert!(decoded.load_state(&wrong_pin).is_err());
    decoded.load_state(&state).unwrap();
    check(&mut decoded, &base.n64, &state, false);
    println!("{mib}MiB snapshot {:x}", Sha256::digest(&state));

    #[cfg(candidate)]
    for b in &mut decoded.n64.bus.rdram_hidden {
        *b ^= 3;
    }
    let flipped = decoded.save_state().unwrap();
    #[cfg(candidate)]
    assert!(flipped != state);
    let expected = if stale { &flipped } else { &state };

    for diff in [false, true] {
        decoded.load_state(&flipped).unwrap();
        let mut dst = fresh();
        #[cfg(candidate)]
        dst.n64
            .bus
            .rdram_hidden
            .copy_from_slice(&decoded.n64.bus.rdram_hidden);
        dst.n64.restore_from(&base.n64, diff);
        check(&mut dst, &base.n64, expected, stale);
        // No dirty visible pages. Hidden bytes alone differ on the candidate.
        decoded.n64.restore_from(&base.n64, diff);
        check(&mut decoded, &base.n64, expected, stale);
        println!(
            "{mib}MiB diff={diff} stale={stale} {:x}",
            Sha256::digest(expected)
        );
    }
    assert!(base.save_state().unwrap() == state);
}

fn main() {
    let stale = match std::env::args().nth(1).as_deref() {
        Some("exact") => false,
        Some("stale") => true,
        _ => panic!("expected exact or stale"),
    };
    for expansion in [false, true] {
        exercise(expansion, stale);
    }
}
