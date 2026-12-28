// Host-only integer oracle. Magnitudes are measured in minimum subnormal units.
// See docs/exact-edges.md for the assumed model rules and delivery limits.
use std::io::{self, Write};

const M: u128 = 1 << 52;
const DEN: u128 = 2 * M;
const END: u64 = 1 << 21;

fn conversion(n: u64, mode: u32) -> (u64, u32) {
    // -2^31 - n / 2^21. The endpoint at -2^31 is even.
    let valid = match mode {
        0 => n <= END / 2,
        1 | 2 => n < END,
        3 => n == 0,
        _ => unreachable!(),
    };
    if valid {
        (0x80000000, if n == 0 { 0 } else { 0x1000 })
    } else {
        (0x7fffffff, 0x20000)
    }
}

fn product(num: u128, negative: bool, mode: u32, fs: bool) -> (u64, u32) {
    // Exact rational num / DEN. For values just below M, round once on
    // the half-unit lattice to test carry before applying the tiny rule.
    let outward = mode == 2 + u32::from(negative);
    let round = |x: u128| {
        let (q, r) = (x / DEN, x % DEN);
        let up = if mode == 0 {
            r > M || (r == M && q % 2 != 0)
        } else {
            outward && r != 0
        };
        q + u128::from(up)
    };
    let (value, flags) = if num >= M * DEN {
        (round(num), if num % DEN == 0 { 0 } else { 0x1000 })
    } else if round(2 * num) == 2 * M {
        (M, 0x1000)
    } else if fs {
        (if outward { M } else { 0 }, 0x3000)
    } else {
        (round(num), 0x3000)
    };
    ((u64::from(negative) << 63) | value as u64, flags)
}

struct Stream {
    sink: io::BufWriter<io::Stdout>,
    counts: [u64; 8],
}

impl Stream {
    fn check(&mut self, a: u64, b: u64, mode: u32, fs: bool, want: (u64, u32)) {
        // b=0 tags conversion. Both multiplication operands are normal.
        let got = if b == 0 {
            let (word, exc) = f64_cvt_w_d_ex(a, mode);
            (u64::from(word as u32), exc)
        } else {
            f64_mul_ex(a, b, mode, fs)
        };
        assert_eq!(got, want, "a={a:016x} b={b:016x} rm={mode} fs={fs} got={got:x?} want={want:x?}");
        let index = match got.1 {
            0 => 0,
            0x1000 => 1,
            0x20000 => 2,
            0x3000 => 3,
            _ => unreachable!(),
        };
        self.counts[index + 4 * usize::from(b != 0)] += 1;
        for word in [a, b, got.0] {
            self.sink.write_all(&word.to_be_bytes()).unwrap();
        }
        self.sink.write_all(&got.1.to_be_bytes()).unwrap();
        self.sink.write_all(&[mode as u8, fs as u8]).unwrap();
    }

    fn grid(&mut self, t: u128) {
        // Largest d giving a normal result and three successively smaller products.
        let last = DEN * t / (M + t);
        for d in last..=last + 3 {
            let num = (M + t) * (DEN - d);
            for signs in 0..4u64 {
                let x = (M + t) as u64 | ((signs & 1) << 63);
                let y = (1023 * M - d) as u64 | ((signs >> 1) << 63);
                for mode in 0..4 {
                    for fs in [false, true] {
                        let want = product(num, signs == 1 || signs == 2, mode, fs);
                        self.check(x, y, mode, fs, want);
                        self.check(y, x, mode, fs, want);
                    }
                }
            }
        }
    }
}

fn main() {
    let lane: u64 = std::env::args().nth(1).unwrap().parse().unwrap();
    assert!(lane < 64);
    let mut stream = Stream {
        sink: io::BufWriter::with_capacity(1 << 18, io::stdout()),
        counts: [0; 8],
    };
    for n in (lane..=END).step_by(64) {
        for mode in 0..4 {
            stream.check(0xc1e0000000000000 + n, 0, mode, false, conversion(n, mode));
        }
    }
    for i in (lane..65536).step_by(64) {
        for base in [0, (1 << 25) - 32768, 47453132 - 32768] {
            stream.grid(u128::from(i + base));
        }
    }
    stream.sink.flush().unwrap();
    for count in stream.counts {
        eprint!("{count} ");
    }
    eprintln!();
}
