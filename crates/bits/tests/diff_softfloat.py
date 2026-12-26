#!/usr/bin/env python3
"""Differential test driver for rattlen64_bits soft-float against C <fenv.h> IEEE-754 + VR4300i FS."""

import math
import os
import random
import struct
import subprocess
import sys
import tempfile

CRATE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

C_ORACLE_SRC = r"""
#pragma STDC FENV_ACCESS ON
#include <fenv.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

static uint32_t f2u(float f) { uint32_t u; memcpy(&u, &f, 4); return u; }
static float u2f(uint32_t u) { float f; memcpy(&f, &u, 4); return f; }

static void set_rm(int rm) {
    switch (rm & 3) {
        case 0: fesetround(FE_TONEAREST); break;
        case 1: fesetround(FE_TOWARDZERO); break;
        case 2: fesetround(FE_UPWARD); break;
        case 3: fesetround(FE_DOWNWARD); break;
    }
}

static uint32_t vr4300_post(uint32_t u, int rm, int fs) {
    uint32_t exp = (u >> 23) & 0xFFu;
    uint32_t frac = u & 0x007FFFFFu;
    uint32_t sign = (u >> 31) & 1u;
    if (exp == 0xFFu && frac != 0u) {
        return 0x7FBFFFFFu; /* canonical MIPS/VR4300i QNaN */
    }
    if (fs && exp == 0u && frac != 0u) {
        int m = rm & 3;
        if (m == 2 && sign == 0u) return 0x00800000u;
        if (m == 3 && sign != 0u) return 0x80800000u;
        return sign << 31;
    }
    return u;
}

static uint32_t do_add(uint32_t a, uint32_t b, int rm, int fs) {
    set_rm(rm);
    volatile float fa = u2f(a), fb = u2f(b);
    volatile float fr = fa + fb;
    return vr4300_post(f2u(fr), rm, fs);
}

static uint32_t do_sub(uint32_t a, uint32_t b, int rm, int fs) {
    set_rm(rm);
    volatile float fa = u2f(a), fb = u2f(b);
    volatile float fr = fa - fb;
    return vr4300_post(f2u(fr), rm, fs);
}

static uint32_t do_mul(uint32_t a, uint32_t b, int rm, int fs) {
    set_rm(rm);
    volatile float fa = u2f(a), fb = u2f(b);
    volatile float fr = fa * fb;
    return vr4300_post(f2u(fr), rm, fs);
}

static uint32_t do_cvtsw(uint32_t v_bits, int rm) {
    set_rm(rm);
    volatile int32_t iv = (int32_t)v_bits;
    volatile float fr = (float)iv;
    return f2u(fr);
}

static uint32_t do_truncws(uint32_t b) {
    uint32_t exp = (b >> 23) & 0xFFu;
    uint32_t frac = b & 0x007FFFFFu;
    if (exp == 0xFFu) return 0x7FFFFFFFu;
    volatile float f = u2f(b);
    if (f >= 2147483648.0f || f < -2147483648.0f) return 0x7FFFFFFFu;
    int32_t r = (int32_t)f;
    return (uint32_t)r;
}

static uint32_t do_cvtws(uint32_t b, int rm) {
    uint32_t exp = (b >> 23) & 0xFFu;
    if (exp == 0xFFu) return 0x7FFFFFFFu;
    volatile float f = u2f(b);
    if (f >= 2147483648.0f || f < -2147483648.0f) return 0x7FFFFFFFu;
    set_rm(rm);
    volatile double d = (double)f;
    volatile double r = rint(d);
    if (r >= 2147483648.0 || r < -2147483648.0) return 0x7FFFFFFFu;
    return (uint32_t)(int32_t)r;
}

int main(void) {
    char op[32];
    while (scanf("%31s", op) == 1) {
        if (strcmp(op, "add") == 0) {
            uint32_t a, b; int rm, fs;
            if (scanf("%x %x %d %d", &a, &b, &rm, &fs) == 4)
                printf("%08x\n", do_add(a, b, rm, fs));
        } else if (strcmp(op, "sub") == 0) {
            uint32_t a, b; int rm, fs;
            if (scanf("%x %x %d %d", &a, &b, &rm, &fs) == 4)
                printf("%08x\n", do_sub(a, b, rm, fs));
        } else if (strcmp(op, "mul") == 0) {
            uint32_t a, b; int rm, fs;
            if (scanf("%x %x %d %d", &a, &b, &rm, &fs) == 4)
                printf("%08x\n", do_mul(a, b, rm, fs));
        } else if (strcmp(op, "cmp") == 0) {
            uint32_t a, b;
            if (scanf("%x %x", &a, &b) == 2) {
                volatile float fa = u2f(a), fb = u2f(b);
                printf("%d%d%d\n", (fa == fb) ? 1 : 0, (fa < fb) ? 1 : 0, (fa <= fb) ? 1 : 0);
            }
        } else if (strcmp(op, "cvtsw") == 0) {
            uint32_t v; int rm;
            if (scanf("%x %d", &v, &rm) == 2)
                printf("%08x\n", do_cvtsw(v, rm));
        } else if (strcmp(op, "truncws") == 0) {
            uint32_t b;
            if (scanf("%x", &b) == 1)
                printf("%08x\n", do_truncws(b));
        } else if (strcmp(op, "cvtws") == 0) {
            uint32_t b; int rm;
            if (scanf("%x %d", &b, &rm) == 2)
                printf("%08x\n", do_cvtws(b, rm));
        } else if (strcmp(op, "pred") == 0) {
            uint32_t b;
            if (scanf("%x", &b) == 1) {
                uint32_t exp = (b >> 23) & 0xFFu;
                uint32_t frac = b & 0x007FFFFFu;
                int is_nan = (exp == 0xFFu && frac != 0u);
                int is_inf = (exp == 0xFFu && frac == 0u);
                int is_zero = ((b & 0x7FFFFFFFu) == 0u);
                int is_sub = (exp == 0u && frac != 0u);
                uint32_t fl1 = is_sub ? (b & 0x80000000u) : b;
                printf("%d%d%d%d %08x %08x %08x %08x\n",
                       is_nan, is_inf, is_zero, is_sub,
                       b & 0x7FFFFFFFu, b ^ 0x80000000u, b, fl1);
            }
        }
    }
    return 0;
}
"""


def build_binaries(tmpdir: str):
    # 1. Build rattlen64_bits lib
    subprocess.run(["cargo-rattle", "build", "--lib"], cwd=CRATE_DIR, check=True, stdout=subprocess.DEVNULL)
    rto = os.path.join(CRATE_DIR, "target", "debug", "rattlen64_bits.rto")
    rts = os.path.join(CRATE_DIR, "target", "debug", "rattlen64_bits.rts")
    if os.path.lexists(rts):
        os.unlink(rts)
    os.symlink(rto, rts)

    # 2. Build Rattle softfloat_selftest binary
    rattle_bin = os.path.join(tmpdir, "softfloat_selftest")
    std = "/opt/rattle/std"
    cmd = [
        "/opt/rattle/rattle", "build", "--unproved",
        "--crate-name", "softfloat_selftest",
        "--output", rattle_bin,
        "--library-crates", "core,os,access,heap,global,alloc,std,rattlen64_bits",
        f"core={std}/core.rti",
        f"os={std}/os.rti",
        f"access={std}/access.rti",
        f"heap={std}/heap.rti",
        f"global={std}/global.rti",
        f"alloc={std}/alloc.rti",
        f"std={std}/std.rti",
        f"rattlen64_bits={os.path.join(CRATE_DIR, 'target', 'debug', 'rattlen64_bits.rti')}",
        f"softfloat_selftest={os.path.join(CRATE_DIR, 'tests', 'softfloat_selftest.rt')},core,std,rattlen64_bits",
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # 3. Build C IEEE-754 <fenv.h> oracle
    c_src = os.path.join(tmpdir, "oracle.c")
    c_bin = os.path.join(tmpdir, "oracle")
    with open(c_src, "w") as f:
        f.write(C_ORACLE_SRC)
    subprocess.run(
        ["gcc", "-O0", "-frounding-math", "-fno-builtin", c_src, "-lm", "-o", c_bin],
        check=True,
    )
    return rattle_bin, c_bin


def f32_to_u32(x: float) -> int:
    return struct.unpack(">I", struct.pack(">f", x))[0]


def generate_vectors():
    rng = random.Random(0x5A64_77C0)
    # Targeted floating-point boundary values + IEEE-754 corner cases
    special = [
        # Representative negative/fractional floats
        0xC5801800,  # -4099.0
        0xC4801800,  # -1024.75
        0xC5003000,  # -2051.0
        0xC1A00000,  # -20.0
        0x3E800000,  # +0.25
        0x40800000,  # +4.0
        0x3EAAAAAB,  # ~1/3
        # Signed zeros
        0x00000000,  # +0.0
        0x80000000,  # -0.0
        # Subnormals & min normal boundary
        0x00000001,  # +min subnormal
        0x80000001,  # -min subnormal
        0x00000002,
        0x00400000,  # 0.5 * min_normal
        0x80400000,
        0x007FFFFE,
        0x007FFFFF,  # +max subnormal
        0x807FFFFF,  # -max subnormal
        0x00800000,  # +min normal
        0x80800000,  # -min normal
        0x00800001,
        0x01000000,  # 2 * min normal
        # Unit & half-ulp boundaries
        0x3F000000,  # +0.5
        0xBF000000,  # -0.5
        0x3F7FFFFF,  # 1.0 - 2^-24
        0x3F800000,  # +1.0
        0xBF800000,  # -1.0
        0x3F800001,  # 1.0 + 2^-23
        0x3FC00000,  # +1.5
        0xBFC00000,  # -1.5
        0x40000000,  # +2.0
        0x40200000,  # +2.5
        0xBF000001,
        # Exact rounding / sticky boundary scales around 1.0
        0x33800000,  # 2^-24 (exact half ulp of 1.0)
        0xB3800000,  # -2^-24
        0x33000000,  # 2^-25 (exact half ulp of 0.5)
        0xB3000000,  # -2^-25
        0x32800000,  # 2^-26
        0xB2800000,  # -2^-26
        0x33800001,  # 2^-24 + tiny
        # Integer boundary floats
        0x4B000000,  # 2^23
        0x4B800000,  # 2^24
        0x4EFFFFFF,  # 2147483520.0 (max i32-representable f32)
        0xCEFFFFFF,  # -2147483520.0
        0x4F000000,  # +2^31 (overflow for i32)
        0xCF000000,  # -2^31 (i32::MIN)
        0xCF000001,  # -2^31 - 256 (overflow for i32)
        # Overflow boundary floats
        0x7F000000,  # 2^127
        0xFF000000,  # -2^127
        0x7F7FFFFE,
        0x7F7FFFFF,  # +MAX_FINITE
        0xFF7FFFFF,  # -MAX_FINITE
        0x5F800000,  # 2^64 (squares to overflow)
        0xDF800000,  # -2^64
        # Infinities & NaNs
        0x7F800000,  # +Inf
        0xFF800000,  # -Inf
        0x7FBFFFFF,  # MIPS QNaN
        0x7FC00000,  # x86 QNaN / MIPS SNaN
        0x7F800001,  # payload NaN
        0xFFFFFFFF,  # negative NaN
    ]

    lines = []
    counts = {k: 0 for k in ["add", "sub", "mul", "cmp", "cvtsw", "truncws", "cvtws", "pred"]}

    def emit(op, *args):
        counts[op] += 1
        lines.append(" ".join([op] + list(args)))

    # 1. All predicates on special + 1000 random
    for x in special:
        emit("pred", f"{x:08x}")
    for _ in range(1000):
        emit("pred", f"{rng.getrandbits(32):08x}")

    # 2. Pairwise special matrix for add/sub/mul (subset of 24 key corners across all 4 rm x 2 fs)
    core = special[:10] + [
        0x00000001, 0x80000001, 0x007FFFFF, 0x00800000,
        0x3F800000, 0xBF800000, 0x33800000, 0xB3000000,
        0x32800000, 0x7F7FFFFF, 0xFF7FFFFF, 0x7F800000,
        0xFF800000, 0x7FBFFFFF,
    ]
    for a in core:
        for b in core:
            rm = (a ^ b) & 3
            for fs in (0, 1):
                emit("add", f"{a:08x}", f"{b:08x}", str(rm), str(fs))
                emit("sub", f"{a:08x}", f"{b:08x}", str(rm), str(fs))
                emit("mul", f"{a:08x}", f"{b:08x}", str(rm), str(fs))

    # 3. Exhaustive 4 rounding modes x 2 fs on subnormal + overflow + sticky pairs
    edge_pairs = [
        (0xC5801800, 0x3E800000),  # -4099.0 * 0.25 = -1024.75
        (0xC5801800, 0xC4801800),  # -4099.0 vs -1024.75
        (0xC5003000, 0xC1A00000),  # -2051.0 vs -20.0
        (0x00000000, 0x80000000),  # +0.0 vs -0.0
        (0x80000000, 0x80000000),  # -0.0 vs -0.0
        (0x3F800000, 0xBF800000),  # +1.0 vs -1.0
        (0x3F800000, 0x33800000),  # 1.0 + 2^-24 (even tie)
        (0x3F800001, 0x33800000),  # (1+ulp) + 2^-24 (odd tie)
        (0x3F800000, 0xB3000000),  # 1.0 - 2^-25 (borrow tie)
        (0x3F800000, 0xB2800000),  # 1.0 - 2^-26 (borrow sticky)
        (0x00800000, 0x3F000000),  # min_norm * 0.5 -> subnormal
        (0x80800000, 0x3F000000),  # -min_norm * 0.5 -> -subnormal
        (0x00800000, 0x00800000),  # min_norm * min_norm -> deep underflow
        (0x80800000, 0x00800000),  # -min_norm * min_norm -> deep neg underflow
        (0x007FFFFF, 0x00000001),  # max_sub + min_sub = min_norm
        (0x00800000, 0x80000001),  # min_norm - min_sub = max_sub
        (0x00800000, 0x3F7FFFFF),  # min_norm * (1 - 2^-24) -> rounds up to min_norm in RN/RP!
        (0x7F7FFFFF, 0x7F7FFFFF),  # max_fin + max_fin / max_fin * max_fin -> overflow
        (0xFF7FFFFF, 0xFF7FFFFF),  # -max_fin + -max_fin -> neg overflow
        (0x7F7FFFFF, 0x40000000),  # max_fin * 2 -> overflow
        (0xFF7FFFFF, 0x40000000),  # -max_fin * 2 -> neg overflow
        (0x7F800000, 0xFF800000),  # +Inf + -Inf -> QNaN
        (0x7F800000, 0x00000000),  # +Inf * +0.0 -> QNaN
        (0x00000001, 0x00000000),  # subnormal + 0.0
        (0x80000001, 0x00000000),  # -subnormal + 0.0
    ]
    for a, b in edge_pairs:
        for rm in range(4):
            for fs in (0, 1):
                emit("add", f"{a:08x}", f"{b:08x}", str(rm), str(fs))
                emit("sub", f"{a:08x}", f"{b:08x}", str(rm), str(fs))
                emit("mul", f"{a:08x}", f"{b:08x}", str(rm), str(fs))

    # 4. Comparisons across full special x special + 2000 random pairs
    for a in special:
        for b in special[:20]:
            emit("cmp", f"{a:08x}", f"{b:08x}")
    for _ in range(2000):
        emit("cmp", f"{rng.getrandbits(32):08x}", f"{rng.getrandbits(32):08x}")

    # 5. Targeted random stress for add/sub/mul (15,000+ vectors)
    def rand_float_bits(kind: int) -> int:
        sign = rng.randint(0, 1) << 31
        if kind == 0:  # full random
            return rng.getrandbits(32)
        elif kind == 1:  # normal mid-range
            exp = rng.randint(100, 155)
            return sign | (exp << 23) | rng.getrandbits(23)
        elif kind == 2:  # subnormal / near-subnormal
            exp = rng.choice([0, 0, 1, 2, 3, 126, 127])
            return sign | (exp << 23) | rng.getrandbits(23)
        elif kind == 3:  # near-overflow
            exp = rng.choice([127, 128, 250, 253, 254])
            return sign | (exp << 23) | rng.getrandbits(23)
        else:  # close exponents (cancellation & sticky test)
            exp = rng.randint(1, 254)
            return sign | (exp << 23) | rng.getrandbits(23)

    for i in range(6000):
        kind = i % 5
        if kind == 4:
            base_exp = rng.randint(2, 253)
            delta = rng.randint(-28, 28)
            eb = max(0, min(254, base_exp + delta))
            a = (rng.randint(0, 1) << 31) | (base_exp << 23) | rng.getrandbits(23)
            b = (rng.randint(0, 1) << 31) | (eb << 23) | rng.getrandbits(23)
        else:
            a = rand_float_bits(kind)
            b = rand_float_bits(kind)
        rm = i & 3
        fs = (i >> 2) & 1
        emit("add", f"{a:08x}", f"{b:08x}", str(rm), str(fs))
        emit("sub", f"{a:08x}", f"{b:08x}", str(rm), str(fs))
        emit("mul", f"{a:08x}", f"{b:08x}", str(rm), str(fs))

    # 6. CVT.S.W: critical integer boundaries + 3000 random across all 4 rounding modes
    crit_ints = [
        0, 1, -1, 2, -2, -20, -1024, -2051, -4099, 4099,
        (1 << 23) - 1, 1 << 23, (1 << 23) + 1,
        (1 << 24) - 1, 1 << 24, (1 << 24) + 1, (1 << 24) + 2, (1 << 24) + 3,
        -((1 << 24) - 1), -(1 << 24), -((1 << 24) + 1), -((1 << 24) + 2), -((1 << 24) + 3),
        (1 << 25) - 1, (1 << 25) + 1, (1 << 25) + 2, (1 << 25) + 3,
        0x7FFFFFFF, 0x7FFFFFFE, 0x7FFFFF80, 0x7FFFFFBF, 0x7FFFFFC0, 0x7FFFFFC1,
        -0x80000000, -0x7FFFFFFF, -0x7FFFFF80, -0x7FFFFFC0,
    ]
    for v in crit_ints:
        u = v & 0xFFFFFFFF
        for rm in range(4):
            emit("cvtsw", f"{u:08x}", str(rm))
    for i in range(3000):
        u = rng.getrandbits(32)
        emit("cvtsw", f"{u:08x}", str(i & 3))

    # 7. TRUNC.W.S & CVT.W.S: all special + 3000 random floats spanning exponents 0..255
    for x in special:
        emit("truncws", f"{x:08x}")
        for rm in range(4):
            emit("cvtws", f"{x:08x}", str(rm))
    for i in range(3000):
        sign = rng.randint(0, 1) << 31
        exp = rng.choice([0, 1, 125, 126, 127, 128, 129, 130, 137, 139, 149, 150, 151, 156, 157, 158, 159, 254, 255])
        frac = rng.choice([0, 1, 0x3FFFFF, 0x400000, 0x400001, 0x7FFFFF, rng.getrandbits(23)])
        x = sign | (exp << 23) | frac
        emit("truncws", f"{x:08x}")
        emit("cvtws", f"{x:08x}", str(i & 3))

    return lines, counts


def verify_python_float_sanity():
    """Direct Python IEEE-754 struct sanity check for representative float constants."""
    assert f32_to_u32(-4099.0) == 0xC5801800
    assert f32_to_u32(-1024.75) == 0xC4801800
    assert f32_to_u32(-2051.0) == 0xC5003000
    assert f32_to_u32(-20.0) == 0xC1A00000


def main():
    verify_python_float_sanity()
    with tempfile.TemporaryDirectory() as tmpdir:
        rattle_bin, c_bin = build_binaries(tmpdir)

        # Built-in self-test check (empty stdin)
        st = subprocess.run([rattle_bin], input="", text=True, capture_output=True, check=True)
        assert st.stdout.strip() == "SELFTEST_OK", f"Built-in selftest failed: {st.stdout!r}"

        lines, counts = generate_vectors()
        payload = "\n".join(lines) + "\n"

        r_out = subprocess.run([rattle_bin], input=payload, text=True, capture_output=True, check=True).stdout.splitlines()
        c_out = subprocess.run([c_bin], input=payload, text=True, capture_output=True, check=True).stdout.splitlines()

        assert len(r_out) == len(lines), f"Rattle output count {len(r_out)} != {len(lines)}"
        assert len(c_out) == len(lines), f"C oracle output count {len(c_out)} != {len(lines)}"

        mismatches = []
        for idx, (vec, got, exp) in enumerate(zip(lines, r_out, c_out)):
            if got != exp:
                mismatches.append((idx, vec, got, exp))
                if len(mismatches) >= 20:
                    break

        total = len(lines)
        if mismatches:
            print(f"FAILED: {len(mismatches)}+ mismatches out of {total} vectors:")
            for idx, vec, got, exp in mismatches:
                print(f"  [{idx}] {vec} -> rattle={got} oracle={exp}")
            sys.exit(1)

        print(f"PASS: {total} / {total} differential vectors matched 100% bit-for-bit!")
        for k, v in counts.items():
            print(f"  {k:8s}: {v:6d} vectors")


if __name__ == "__main__":
    main()
