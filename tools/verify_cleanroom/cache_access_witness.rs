// A read and a write each start from a fresh miss. The index and offset in
// the virtual address differ from their counterparts in the physical address.
const REFILL: usize = 0x1030;
const VICTIM: usize = 0x0890;
const INDEX: usize = 393;

fn access(width: usize, v: usize, p: usize, old: DCacheLine, size: usize, write: bool) -> bool {
    let va = 0xffff_ffff_8000_1890 + v as u64;
    let pa = (REFILL + p) as u32;
    let mut c = Cache::new();
    c.dcache[INDEX] = old;
    c.wb_count = u64::MAX;
    c.fill_count = u64::MAX;
    c.inval_count = 17;
    c.last_wb_addr = 32;
    let mut ram: Vec<u8> = (0..size).map(|i| 1 + (i % 251) as u8).collect();
    let mut expected_ram = ram.clone();
    let mut expected = c.dcache.clone();
    let icache = c.icache.clone();
    let evict = old.valid && old.dirty;
    if evict {
        let n = 16.min(size - VICTIM);
        expected_ram[VICTIM..VICTIM + n].copy_from_slice(&old.data[..n]);
    }
    let line = &mut expected[INDEX];
    line.valid = true;
    line.tag = 1;
    line.data = core::array::from_fn(|i| *expected_ram.get(REFILL + i).unwrap_or(&0));
    line.dirty = write;
    line.written_mask = 0;
    if write {
        let val = 0x1023_4567_89ab_cdefu64;
        line.data[p..p + width].copy_from_slice(&val.to_be_bytes()[8 - width..]);
        line.written_mask = ((1u16 << width) - 1) << p;
        match width {
            1 => dcache_write_u8_vi(&mut c, &mut ram, va, pa, val as u8),
            2 => dcache_write_u16_vi(&mut c, &mut ram, va, pa, val as u16),
            4 => dcache_write_u32_vi(&mut c, &mut ram, va, pa, val as u32),
            8 => dcache_write_u64_vi(&mut c, &mut ram, va, pa, val),
            _ => unreachable!(),
        }
    } else if !read(&mut c, &mut ram, va, pa, &line.data[p..p + width]) {
        return false;
    }
    c.dcache == expected && ram == expected_ram && c.icache == icache
        && c.inval_count == 17 && c.fill_count == 0
        && c.wb_count == (if evict { 0 } else { u64::MAX })
        && c.last_wb_valid == evict
        && c.last_wb_addr == (if evict { VICTIM as u32 } else { 32 })
}

fn read(c: &mut Cache, ram: &mut [u8], va: u64, pa: u32, lane: &[u8]) -> bool {
    let mut buf = [0; 8];
    buf[8 - lane.len()..].copy_from_slice(lane);
    let actual = match lane.len() {
        1 => dcache_read_u8_vi(c, ram, va, pa) as u64,
        2 => dcache_read_u16_vi(c, ram, va, pa) as u64,
        4 => dcache_read_u32_vi(c, ram, va, pa) as u64,
        8 => dcache_read_u64_vi(c, ram, va, pa),
        _ => unreachable!(),
    };
    actual == u64::from_be_bytes(buf)
}

fn main() {
    let mut cases = 0;
    let dirty = DCacheLine {
        valid: true,
        dirty: true,
        tag: 0,
        data: core::array::from_fn(|i| 0xe0 + i as u8),
        written_mask: 0x2431,
    };
    let clean = DCacheLine { dirty: false, written_mask: 0, ..dirty };
    let invalid = DCacheLine { valid: false, ..dirty };
    for old in [clean, invalid, dirty] {
        for width in [1, 2, 4, 8] {
            for v in 0..=16 - width {
                for p in 0..=16 - width {
                    for size in [REFILL + 16, REFILL + 9, VICTIM + 7] {
                        for write in [false, true] {
                            if !access(width, v, p, old, size, write) {
                                let op = if write { "write" } else { "read" };
                                println!("{}_u{} dirty={}", op, width * 8, old.valid && old.dirty);
                                return;
                            }
                            cases += 1;
                        }
                    }
                }
            }
        }
    }
    println!("ok {}", cases);
}
