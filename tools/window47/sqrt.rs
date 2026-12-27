// Scale positive finite x to [1,4) by an even power of two.
// Compare exact integer squares at the unrounded result and the midpoint.
fn check_root(input: u64, p: u32, bias: u64) {
    let unit = 1u64 << p;
    let exponent = (input >> p) as i32;
    let (mantissa, power) = if exponent == 0 {
        let shift = p - input.ilog2();
        (input << shift, 1 - bias as i32 - shift as i32)
    } else {
        (unit + input % unit, exponent - bias as i32)
    };
    let n = u128::from(mantissa) << (p + power.rem_euclid(2) as u32);
    let q = n.isqrt();
    let exact = q * q == n;
    let mid = (2 * q + 1).pow(2);
    let nearest = 4 * n > mid || (4 * n == mid && q % 2 == 1);
    let output_exp = (bias as i32 + power.div_euclid(2)) as u64;
    for rm in 0..4 {
        let increment = (rm == 0 && nearest) || (rm == 2 && !exact);
        let expected = ((output_exp << p) + (q as u64 - unit) + u64::from(increment),
                        if exact { 0 } else { 0x1000 });
        let actual = if p == 23 {
            let (bits, flags) = f32_sqrt_ex(input as u32, rm, false);
            (u64::from(bits), flags)
        } else {
            f64_sqrt_ex(input, rm, false)
        };
        assert_eq!(actual, expected, "p={p} input={input:#x} rm={rm}");
    }
}

fn main() {
    let full = std::env::args().nth(1).as_deref() == Some("--full");
    let inputs = if full { 1..0x7f80_0000u64 } else { 0x3f80_0000..0x4080_0000 };
    let count = (inputs.end - inputs.start) * 4;
    let threads = 8;
    std::thread::scope(|scope| {
        for lane in 0..threads {
            let range = inputs.clone();
            scope.spawn(move || {
                for bits in (range.start+lane..range.end).step_by(threads as usize) {
                    check_root(bits, 23, 127);
                }
                // Stratify the positive binary64 range [1,4) by bin ends.
                for i in (lane..1u64 << 20).step_by(threads as usize) {
                    let first = (1023 << 52) + (i << 33);
                    check_root(first, 52, 1023);
                    check_root(first + (1 << 33) - 1, 52, 1023);
                }
            });
        }
    });
    println!("SQRT.S {count} comparisons, SQRT.D 8388608 comparisons passed");
}
