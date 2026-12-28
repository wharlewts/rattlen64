"""Opt-in host check of the experimental MUL.S/D tininess rule, using exact products."""
from math import isqrt
from pathlib import Path
import shutil
import tempfile

from arithmetic_mutations import ROOT, run

# Normal operands m+t and one-d encode a product below minimum normal
# by delta/(2*m) subnormal ulps. Full precision immediately below the
# boundary has spacing 1/2 such ulp. Compute distances as integers in
# the host harness, independently of the emulator's sticky-bit logic.
CHECK = r'''{
    let m = 1u128 << FRACTION;
    let one = BIAS * m;
    let mut count = 0u64;
    let mut errors = 0u64;
    for t in (0..4096u128).chain([EXTRAS]) {
        let first = 2 * m * t / (m + t) + 1;
        for d in [first, first + 1, 2*t] {
            if d == 0 || d > m || (m + t) * (2*m - d) >= 2*m*m { continue; }
            let delta = 2*m*m - (m + t) * (2*m - d);
            for sign in 0..2u32 {
                let s = (sign as u128) << SIGN_BIT;
                for mode in 0..4u32 {
                    let outward = mode == 2 + sign;
                    let carry = (mode == 0 && 2*delta <= m) || (outward && delta < m);
                    for fs in [false, true] {
                        let (mag, flags) = if carry || fs {
                            (if carry || outward { m } else { 0 }, if carry { 4096 } else { 12288 })
                        } else {
                            // Without carry, retain raw denormal rounding for non-FS.
                            let q = delta / (2*m);
                            let r = delta % (2*m);
                            let down = if mode == 0 {
                                r > m || (r == m && q % 2 == 1)
                            } else { !outward && r != 0 };
                            (m - q - (down as u128), 12288)
                        };
                        let a = (s + m + t) as WORD;
                        let b = (one - d) as WORD;
                        for (x, y) in [(a,b), (b,a)] {
                            let result = MUL(x, y, mode, fs);
                            if result != ((s + mag) as WORD, flags) {
                                if errors == 0 {
                                    eprintln!("first mismatch a={x:x} b={y:x} rm={mode} fs={fs} got={result:x?}");
                                }
                                errors += 1;
                            }
                            count += 1;
                        }
                    }
                }
            }
        }
    }
    (count, errors)
}'''


def check(width, fraction, bias):
    m = 1 << fraction
    edges = [isqrt(m//4), isqrt(m//2), m//4, m//2, m-2]
    extras = [edge+i for edge in edges for i in (-1, 0, 1)]
    expr = (CHECK.replace('FRACTION', str(fraction)).replace('BIAS', str(bias))
            .replace('EXTRAS', ','.join(map(str, extras))).replace('SIGN_BIT', str(width-1))
            .replace('WORD', f'u{width}').replace('MUL', f'f{width}_mul_ex'))
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        shutil.copytree(ROOT/'bits/src', folder/'bits/src')
        count, errors = run(folder, expr)
    print(f'binary{width} {count} checks, {errors} mismatches')
    return count > 0 and errors == 0


if __name__ == '__main__':
    raise SystemExit(int(not all([check(32, 23, 127), check(64, 52, 1023)])))
