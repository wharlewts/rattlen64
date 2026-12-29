// Independent resident-read oracle. Exercise index, tag and address rollover.
fn witness(width: usize, va: u64, pa: u32) -> bool {
    let mut c = Cache::new();
    let mut ram = [0x55; 128];
    c.last_wb_valid = true;
    c.last_wb_addr = 16;
    let mut expected = [0u8; 8];
    for j in 0..width {
        let v = va.wrapping_add(j as u64);
        let p = pa.wrapping_add(j as u32);
        let index = ((v >> 4) & 511) as usize;
        let line = &mut c.dcache[index];
        line.valid = true;
        line.dirty = true;
        line.tag = p >> 12;
        line.written_mask = 0x2345;
        let byte = 0x80 + j as u8;
        line.data[(p & 15) as usize] = byte;
        expected[8 - width + j] = byte;
    }
    let lines = c.dcache.clone();
    let icache = c.icache.clone();
    let actual = match width {
        2 => dcache_read_u16_vi(&mut c, &mut ram, va, pa) as u64,
        4 => dcache_read_u32_vi(&mut c, &mut ram, va, pa) as u64,
        8 => dcache_read_u64_vi(&mut c, &mut ram, va, pa),
        _ => unreachable!(),
    };
    actual == u64::from_be_bytes(expected) && c.dcache == lines && c.icache == icache
        && c.fill_count == 0 && c.wb_count == 0 && c.inval_count == 0
        && c.last_wb_valid && c.last_wb_addr == 16 && ram == [0x55; 128]
}

fn main() {
    let mut cases = 0;
    for width in [2, 4, 8] {
        for virtual_base in [0x1030, 0x1ff0, 0xffff_fff0, u64::MAX - 15] {
            for physical_base in [0x0030, 0x0ff0, u32::MAX - 15] {
                for offset in 0..16 {
                    let va = virtual_base + offset as u64;
                    let pa = physical_base + offset;
                    if !witness(width, va, pa) {
                        println!("read_u{} offset={}", width * 8, offset);
                        return;
                    }
                    cases += 1;
                }
            }
        }
    }
    println!("ok {}", cases);
}
