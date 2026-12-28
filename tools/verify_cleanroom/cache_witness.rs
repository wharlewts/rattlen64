// Host-only control for the executable Rust subset of the cache crate.
// Compare every valid pair of VA/PA line offsets with a byte-array oracle.
fn frame(c: &Cache) -> (u64, u64, u64, bool, u32) {
    (c.wb_count, c.fill_count, c.inval_count, c.last_wb_valid, c.last_wb_addr)
}

fn witness(width: usize, va: u64, pa: u32, dirty: bool) -> Option<&'static str> {
    let index = ((va >> 4) & 511) as usize;
    let start = (pa & 15) as usize;
    let range = start..start + width;
    let mut c = Cache::new();
    let mut ram = [0xaau8; 64];
    c.dcache[index] = DCacheLine {
        valid: true,
        dirty,
        tag: pa >> 12,
        data: core::array::from_fn(|i| 0x80 + i as u8),
        written_mask: if dirty { 0xa55a } else { 0 },
    };
    let mut expected = c.dcache.clone();
    let instructions = c.icache.clone();
    let metadata = frame(&c);
    let mut bytes = [0u8; 8];
    bytes[8 - width..].copy_from_slice(&expected[index].data[range.clone()]);
    let value = match width {
        1 => dcache_read_u8_vi(&mut c, &mut ram, va, pa) as u64,
        2 => dcache_read_u16_vi(&mut c, &mut ram, va, pa) as u64,
        4 => dcache_read_u32_vi(&mut c, &mut ram, va, pa) as u64,
        8 => dcache_read_u64_vi(&mut c, &mut ram, va, pa),
        _ => unreachable!(),
    };
    if value != u64::from_be_bytes(bytes) || c.dcache != expected || c.icache != instructions
        || frame(&c) != metadata || ram != [0xaa; 64] {
        return Some("read");
    }
    let store = 0x1023_4567_89ab_cdefu64;
    expected[index].data[range].copy_from_slice(&store.to_be_bytes()[8 - width..]);
    expected[index].dirty = true;
    expected[index].written_mask |= ((1u16 << width) - 1) << start;
    match width {
        1 => dcache_write_u8_vi(&mut c, &mut ram, va, pa, store as u8),
        2 => dcache_write_u16_vi(&mut c, &mut ram, va, pa, store as u16),
        4 => dcache_write_u32_vi(&mut c, &mut ram, va, pa, store as u32),
        8 => dcache_write_u64_vi(&mut c, &mut ram, va, pa, store),
        _ => unreachable!(),
    }
    if c.dcache != expected || c.icache != instructions || frame(&c) != metadata || ram != [0xaa; 64] {
        return Some("write");
    }
    None
}

fn main() {
    let mut cases = 0;
    for width in [1, 2, 4, 8] {
        for va in 0..=16 - width {
            for pa in 0..=16 - width {
                for dirty in [false, true] {
                    let v = 0xffff_ffff_ffff_fff0 | va as u64;
                    let p = 0xffff_efe0 | pa as u32;
                    if let Some(access) = witness(width, v, p, dirty) {
                        println!("{}_u{}", access, width * 8);
                        return;
                    }
                    cases += 1;
                }
            }
        }
    }
    println!("ok {}", cases);
}
