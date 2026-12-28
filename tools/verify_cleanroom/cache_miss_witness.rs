// Host controls with a synthetic single-line victim and fixed new physical tag.
// Keep this byte oracle independent of model selectors and bitmask expressions.
fn frame(c: &Cache) -> (u64, u64, u64, bool, u32) {
    (c.wb_count, c.fill_count, c.inval_count, c.last_wb_valid, c.last_wb_addr)
}

fn simulate(old: &DCacheLine, base: usize, mode: &mut u32, ram: &mut [u8]) {
    let repeat = *mode & 128 != 0 && base < 0x03f0_0000;
    let count = if repeat { *mode as usize % 128 + 1 } else { 16 };
    if repeat {
        *mode -= 128;
    }
    let mut addr = base;
    for i in 0..count {
        let slot = if repeat { 8 + i % 8 } else { i };
        if let Some(byte) = ram.get_mut(addr) {
            *byte = old.data[slot];
        }
        addr += 1;
        if repeat && addr % 2048 == 0 {
            addr -= 2048;
        }
    }
}

fn witness(victim: DCacheLine, off: usize, initial_mode: u32, len: usize) -> bool {
    let mut c = Cache::new();
    let mut mode = initial_mode;
    let mut ram: Vec<u8> = (0..len).map(|i| (i % 251) as u8).collect();
    let index = 256 + off / 16;
    let va = (0xffff_ffff_8000_1000 + off as u64) | 5;
    let pa = 4096 + off;
    let victim_base = victim.tag as usize * 4096 + off;
    c.dcache[index] = victim;
    c.wb_count = u64::MAX;
    c.fill_count = u64::MAX;
    c.inval_count = 7;
    let mut wanted = frame(&c);
    let mut expected_ram = ram.clone();
    let mut expected_mode = initial_mode;
    let mut expected = c.dcache.clone();
    let icache = c.icache.clone();
    if !victim.valid || victim.tag != 1 {
        if victim.valid && victim.dirty {
            simulate(&victim, victim_base, &mut expected_mode, &mut expected_ram);
            wanted.0 = 0;
            wanted.3 = true;
            wanted.4 = victim_base as u32;
        }
        expected[index] = DCacheLine {
            valid: true,
            dirty: false,
            tag: 1,
            data: core::array::from_fn(|i| *expected_ram.get(pa + i).unwrap_or(&0)),
            written_mask: 0,
        };
        wanted.1 = 0;
    }
    dcache::dcache_ensure_line_vi_mi(&mut c, &mut ram, va, (pa + 5) as u32, &mut mode);
    c.dcache == expected && c.icache == icache && frame(&c) == wanted
        && ram == expected_ram && mode == expected_mode
}

fn main() {
    let line = DCacheLine {
        valid: true,
        dirty: true,
        tag: 0,
        data: core::array::from_fn(|i| 0xe0 + i as u8),
        written_mask: 0x1111,
    };
    let mut cases = 0;
    for mode in 0x5a00..=0x5aff {
        for (old, off, size) in [
            (line, 4080, 8192),
            (line, 4080, 4087),
            (line, 4080, 8184),
            (line, 0, 0),
            (DCacheLine { valid: false, ..line }, 4080, 8192),
            (DCacheLine { dirty: false, written_mask: 0, ..line }, 4080, 8192),
            (DCacheLine { tag: 1, ..line }, 4080, 8192),
            (DCacheLine { tag: 0x3f00, ..line }, 0, 8192),
        ] {
            if !witness(old, off, mode, size) {
                println!("miss mode={mode} tag={} size={size}", old.tag);
                return;
            }
            cases += 1;
        }
    }
    println!("ok {}", cases);
}
