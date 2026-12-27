// Appended to a temporary Rust translation of crates/bits/src/lib.rt.
// Each little-endian operand pair produces 16 records of (u64 bits, u32 flags).
fn main() {
    use std::io::{Read, Write};
    let width = std::env::args().nth(1).unwrap();
    let mut data = Vec::new();
    std::io::stdin().read_to_end(&mut data).unwrap();
    assert_eq!(data.len() % 16, 0);
    let mut out = std::io::BufWriter::new(std::io::stdout().lock());
    for pair in data.chunks_exact(16) {
        let a = u64::from_le_bytes(pair[..8].try_into().unwrap());
        let b = u64::from_le_bytes(pair[8..].try_into().unwrap());
        for sub in [false, true] {
            for rm in 0..4 {
                for fs in [false, true] {
                    let (bits, cause) = match (width.as_str(), sub) {
                        ("32", false) => {
                            let (v, f) = f32_add_ex(a as u32, b as u32, rm, fs);
                            (u64::from(v), f)
                        }
                        ("32", true) => {
                            let (v, f) = f32_sub_ex(a as u32, b as u32, rm, fs);
                            (u64::from(v), f)
                        }
                        ("64", false) => f64_add_ex(a, b, rm, fs),
                        ("64", true) => f64_sub_ex(a, b, rm, fs),
                        _ => panic!("unknown width"),
                    };
                    out.write_all(&bits.to_le_bytes()).unwrap();
                    out.write_all(&cause.to_le_bytes()).unwrap();
                }
            }
        }
    }
    out.flush().unwrap();
}
