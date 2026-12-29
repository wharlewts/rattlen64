// Model each lane separately across the index 511 -> 0 and tag 1 -> 2 boundary.
const BASE: usize = 0x1ff0;
const VALUE: u64 = 0x1023_4567_89ab_cdef;

fn dispatch(c: &mut Cache, ram: &mut [u8], pa: u32, width: usize, write: bool) -> u64 {
    if write {
        match width {
            1 => dcache_write_u8(c, ram, pa, VALUE as u8),
            2 => dcache_write_u16(c, ram, pa, VALUE as u16),
            4 => dcache_write_u32(c, ram, pa, VALUE as u32),
            8 => dcache_write_u64(c, ram, pa, VALUE),
            _ => unreachable!(),
        }
        return 0;
    }
    match width {
        1 => dcache_read_u8(c, ram, pa) as u64,
        2 => dcache_read_u16(c, ram, pa) as u64,
        4 => dcache_read_u32(c, ram, pa) as u64,
        8 => dcache_read_u64(c, ram, pa),
        _ => unreachable!(),
    }
}

fn witness(width: usize, offset: usize, misses: usize, write: bool) -> bool {
    let mut c = Cache::new();
    let mut ram: Vec<u8> = (0..BASE + 32).map(|i| 1 + (i % 251) as u8).collect();
    for (i, idx) in [511, 0].into_iter().enumerate() {
        c.dcache[idx] = DCacheLine {
            valid: true,
            dirty: true,
            tag: if misses & (1 << i) == 0 { 1 + i as u32 } else { 0 },
            data: core::array::from_fn(|j| 0xc0 + (16 * i + j) as u8),
            written_mask: 0x1234,
        };
    }
    let mut expected = c.dcache.clone();
    let instructions = c.icache.clone();
    let mut memory = ram.clone();
    let mut count = 0;
    let mut last = c.last_wb_addr;
    let mut bytes = [0; 8];
    for j in 0..width {
        let pos = offset + j;
        let (idx, victim) = if pos < 16 { (511, 0xff0) } else { (0, 0) };
        let line = &mut expected[idx];
        if line.tag == 0 {
            memory[victim..victim + 16].copy_from_slice(&line.data);
            count += 1;
            last = victim as u32;
            let base = BASE + (pos / 16) * 16;
            line.data.copy_from_slice(&memory[base..base + 16]);
            line.tag = 1 + (pos / 16) as u32;
            line.dirty = false;
            line.written_mask = 0;
        }
        let lane = pos % 16;
        if write {
            line.data[lane] = VALUE.to_be_bytes()[8 - width + j];
            line.dirty = true;
            line.written_mask |= 1 << lane;
        } else {
            bytes[8 - width + j] = line.data[lane];
        }
    }
    let actual = dispatch(&mut c, &mut ram, (BASE + offset) as u32, width, write);
    actual == u64::from_be_bytes(bytes) && c.dcache == expected && ram == memory
        && c.icache == instructions && c.inval_count == 0 && c.fill_count == count
        && c.wb_count == count && c.last_wb_valid == (count != 0) && c.last_wb_addr == last
}

fn main() {
    let mut cases = 0;
    for width in [1, 2, 4, 8] {
        for offset in 0..16 {
            for misses in 0..4 {
                for write in [false, true] {
                    if !witness(width, offset, misses, write) {
                        let op = if write { "write" } else { "read" };
                        println!("{}_u{} offset={} misses={}", op, width * 8, offset, misses);
                        return;
                    }
                    cases += 1;
                }
            }
        }
    }
    println!("ok {}", cases);
}
