// Finite nonzero operands. Keep the exact rational until the final rounding.
// Test the model's FS-enabled multiplication hypothesis separately.
// Other tiny results use the pre-rounding U|I convention.
fn rational(p: u32, bias: i32, a: u64, b: u64, div: bool, rm: u32, fs: bool) -> (u64, u32) {
    let unit = 1u64 << p;
    let max = 2 * bias + 1;
    let inf = (max as u64) << p;
    let sign = (a ^ b) & (inf + unit);
    let outward = rm == 2 + u32::from(sign != 0);
    let normalize = |v: u64| {
        let e = ((v >> p) & max as u64) as i32;
        let m = v % unit;
        if e == 0 {
            let shift = p - m.ilog2();
            (1 - shift as i32, u128::from(m) << shift)
        } else {
            (e, u128::from(unit + m))
        }
    };
    let (ea, x) = normalize(a);
    let (eb, y) = normalize(b);
    let (n, d, exp) = if div {
        let adjust = i32::from(x < y);
        (x << (p + adjust as u32), y, ea - eb + bias - adjust)
    } else {
        let adjust = i32::from(x * y >= (2u128 << (2 * p)));
        (x * y, u128::from(unit) << adjust, ea + eb - bias + adjust)
    };
    if !div && fs && exp <= 0 {
        // At exponent zero, compare the exact normalized product with
        // the last full-precision value below the minimum normal.
        let last = (2 * u128::from(unit) - 1) * d;
        let carry = (rm == 0 && 2 * n >= 2 * last + d) || (outward && n > last);
        if exp == 0 && carry {
            return (sign | unit, 0x1000);
        }
        return (sign | (unit * u64::from(outward)), 0x3000);
    }
    // Once the magnitude is below 1/2 of the least subnormal, only
    // nonzeroness matters. Clamp the denominator shift before u128 overflow.
    let distance = (1 - exp).clamp(0, p as i32 + 2);
    let den = d << distance;
    let q = (n / den) as u64;
    let tail = n % den;
    let nearest = tail * 2 > den || (tail * 2 == den && q & 1 == 1);
    let rounded = q + u64::from((rm == 0 && nearest) || (outward && tail != 0));
    if exp <= 0 {
        let tiny = if fs && rounded < unit { unit * u64::from(outward) } else { rounded };
        return (sign | tiny, 0x3000);
    }
    if exp >= max || (exp == max - 1 && rounded == 2 * unit) {
        return (sign | (inf - u64::from(rm != 0 && !outward)), 0x5000);
    }
    (sign | (((exp - 1) as u64) * unit + rounded), 0x1000 * u32::from(tail != 0))
}

fn sample(state: &mut u64, p: u32, bias: i32) -> u64 {
    *state = state.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
    let r = *state;
    let max = 2 * bias as u64;
    let e = match r >> 60 {
        0 => 1, 1 => 2, 2 => max, 3 => max - 1, 4 => bias as u64,
        _ => 1 + (r >> 12) % max,
    };
    let mask = (1 << p) - 1;
    let m = match (r >> 56) & 7 {
        0 => 0, 1 => 1, 2 => mask, 3 => mask - 1, _ => r & mask,
    };
    (((max + 2) * ((r >> 55) & 1) + e) << p) | m
}

fn main() {
    let full = std::env::args().any(|arg| arg == "--full");
    let tiny = std::env::args().any(|arg| arg == "--subnormal");
    let pairs = if full { 1 << 20 } else { 1 << 12 };
    std::thread::scope(|scope| {
        for lane in 0..8 {
            scope.spawn(move || {
                let mut seed = 0x5733_e102_4290_a81f ^ lane;
                for (p, bias) in [(23, 127), (52, 1023)] {
                    for index in 0..pairs / 8 {
                        let a = sample(&mut seed, p, bias);
                        let b = sample(&mut seed, p, bias);
                        let sub = |x: u64| {
                            let sign_bit = ((2 * bias as u64) + 2) << p;
                            let shift = (index / 3) % p;
                            (x & sign_bit) | ((x & ((1u64 << p) - 1)) >> shift).max(1)
                        };
                        let a = if tiny && index % 3 != 1 { sub(a) } else { a };
                        let b = if tiny && index % 3 != 0 { sub(b) } else { b };
                        for div in [false, true] {
                            for rm in 0..4 {
                                for fs in [false, true] {
                                    let expected = rational(p, bias, a, b, div, rm, fs);
                                    let actual = match (p, div) {
                                        (23, _) => {
                                            let f = if div { f32_div_ex } else { f32_mul_ex };
                                            let (bits, flags) = f(a as u32, b as u32, rm, fs);
                                            (u64::from(bits), flags)
                                        }
                                        (_, true) => f64_div_ex(a, b, rm, fs),
                                        (_, false) => f64_mul_ex(a, b, rm, fs),
                                    };
                                    assert_eq!(actual, expected,
                                        "p={p} a={a:#x} b={b:#x} div={div} rm={rm} fs={fs}");
                                }
                            }
                        }
                    }
                }
            });
        }
    });
    println!("{} MUL/DIV payload and flag comparisons passed", pairs * 32);
}
