/* Independent IEEE-754 <fenv.h> + SSE2 + VR4300i FTZ C oracle for Track 2 (COP1 FPU).
 * Compile with: gcc -O0 -frounding-math -fno-builtin -mfpmath=sse -msse2 fpu_oracle.c -lm -o fpu_oracle
 */
#pragma STDC FENV_ACCESS ON
#include <emmintrin.h>
#include <fenv.h>
#include <inttypes.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

static uint32_t f2u(float f)  { uint32_t u; memcpy(&u, &f, 4); return u; }
static float    u2f(uint32_t u) { float f;  memcpy(&f, &u, 4); return f; }
static uint64_t d2u(double d) { uint64_t u; memcpy(&u, &d, 8); return u; }
static double   u2d(uint64_t u) { double d; memcpy(&d, &u, 8); return d; }

static void set_rm(int rm) {
    switch (rm & 3) {
        case 0: fesetround(FE_TONEAREST);  break;
        case 1: fesetround(FE_TOWARDZERO); break;
        case 2: fesetround(FE_UPWARD);     break;
        case 3: fesetround(FE_DOWNWARD);   break;
    }
}

static uint32_t vr4300_post_s(uint32_t u, int rm, int fs) {
    uint32_t exp  = (u >> 23) & 0xFFu;
    uint32_t frac = u & 0x007FFFFFu;
    uint32_t sign = (u >> 31) & 1u;
    if (exp == 0xFFu && frac != 0u) return 0x7FBFFFFFu; /* canonical MIPS QNaN */
    if (fs && exp == 0u && frac != 0u) {
        int m = rm & 3;
        if (m == 2 && sign == 0u) return 0x00800000u;
        if (m == 3 && sign != 0u) return 0x80800000u;
        return sign << 31;
    }
    return u;
}

static uint64_t vr4300_post_d(uint64_t u, int rm, int fs) {
    uint64_t exp  = (u >> 52) & 0x7FFull;
    uint64_t frac = u & 0x000FFFFFFFFFFFFFull;
    uint64_t sign = (u >> 63) & 1ull;
    if (exp == 0x7FFull && frac != 0ull) return 0x7FF7FFFFFFFFFFFFull; /* canonical MIPS f64 QNaN */
    if (fs && exp == 0ull && frac != 0ull) {
        int m = rm & 3;
        if (m == 2 && sign == 0ull) return 0x0010000000000000ull;
        if (m == 3 && sign != 0ull) return 0x8010000000000000ull;
        return sign << 63;
    }
    return u;
}

static uint32_t do_bin_s(int op, uint32_t a, uint32_t b, int rm, int fs) {
    set_rm(rm);
    volatile float fa = u2f(a), fb = u2f(b), fr;
    if (op == 0) fr = fa + fb;
    else if (op == 1) fr = fa - fb;
    else if (op == 2) fr = fa * fb;
    else fr = fa / fb;
    return vr4300_post_s(f2u(fr), rm, fs);
}

static uint32_t do_sqrt_s(uint32_t a, int rm, int fs) {
    set_rm(rm);
    __m128 va = _mm_set_ss(u2f(a));
    float fr = _mm_cvtss_f32(_mm_sqrt_ss(va));
    return vr4300_post_s(f2u(fr), rm, fs);
}

static uint64_t do_bin_d(int op, uint64_t a, uint64_t b, int rm, int fs) {
    set_rm(rm);
    volatile double da = u2d(a), db = u2d(b), dr;
    if (op == 0) dr = da + db;
    else if (op == 1) dr = da - db;
    else if (op == 2) dr = da * db;
    else dr = da / db;
    return vr4300_post_d(d2u(dr), rm, fs);
}

static uint64_t do_sqrt_d(uint64_t a, int rm, int fs) {
    set_rm(rm);
    __m128d va = _mm_set_sd(u2d(a));
    double dr = _mm_cvtsd_f64(_mm_sqrt_sd(_mm_setzero_pd(), va));
    return vr4300_post_d(d2u(dr), rm, fs);
}

static uint32_t do_cvt_s_d(uint64_t a, int rm, int fs) {
    set_rm(rm);
    volatile double da = u2d(a);
    volatile float fr = (float)da;
    return vr4300_post_s(f2u(fr), rm, fs);
}

static uint64_t do_cvt_d_s(uint32_t a) {
    uint32_t exp = (a >> 23) & 0xFFu;
    uint32_t frac = a & 0x007FFFFFu;
    if (exp == 0xFFu && frac != 0u) return 0x7FF7FFFFFFFFFFFFull;
    volatile float fa = u2f(a);
    volatile double dr = (double)fa;
    return d2u(dr);
}

static uint32_t do_cvt_w_s(uint32_t b, int rm) {
    uint32_t exp = (b >> 23) & 0xFFu;
    if (exp == 0xFFu) return 0x7FFFFFFFu;
    volatile float f = u2f(b);
    if (f >= 2147483648.0f || f < -2147483648.0f) return 0x7FFFFFFFu;
    set_rm(rm);
    volatile double d = (double)f;
    volatile double r = rint(d);
    if (r >= 2147483648.0 || r < -2147483648.0) return 0x7FFFFFFFu;
    return (uint32_t)(int32_t)(int64_t)r;
}

static uint32_t do_cvt_w_d(uint64_t b, int rm) {
    uint64_t exp = (b >> 52) & 0x7FFull;
    if (exp == 0x7FFull) return 0x7FFFFFFFu;
    volatile double d = u2d(b);
    if (d >= 2147483648.0 || d < -2147483648.0) return 0x7FFFFFFFu;
    set_rm(rm);
    volatile double r = rint(d);
    if (r >= 2147483648.0 || r < -2147483648.0) return 0x7FFFFFFFu;
    return (uint32_t)(int32_t)(int64_t)r;
}

static uint64_t do_cvt_l_s(uint32_t b, int rm) {
    uint32_t exp = (b >> 23) & 0xFFu;
    if (exp == 0xFFu) return 0x7FFFFFFFFFFFFFFFull;
    volatile float f = u2f(b);
    volatile double d = (double)f;
    if (d >= 9223372036854775808.0 || d < -9223372036854775808.0) return 0x7FFFFFFFFFFFFFFFull;
    set_rm(rm);
    volatile double r = rint(d);
    if (r >= 9223372036854775808.0 || r < -9223372036854775808.0) return 0x7FFFFFFFFFFFFFFFull;
    if (r == -9223372036854775808.0) return 0x8000000000000000ull;
    return (uint64_t)(int64_t)r;
}

static uint64_t do_cvt_l_d(uint64_t b, int rm) {
    uint64_t exp = (b >> 52) & 0x7FFull;
    if (exp == 0x7FFull) return 0x7FFFFFFFFFFFFFFFull;
    volatile double d = u2d(b);
    if (d >= 9223372036854775808.0 || d < -9223372036854775808.0) return 0x7FFFFFFFFFFFFFFFull;
    set_rm(rm);
    volatile double r = rint(d);
    if (r >= 9223372036854775808.0 || r < -9223372036854775808.0) return 0x7FFFFFFFFFFFFFFFull;
    if (r == -9223372036854775808.0) return 0x8000000000000000ull;
    return (uint64_t)(int64_t)r;
}

static uint32_t do_cvt_s_w(uint32_t v, int rm) {
    set_rm(rm);
    volatile int32_t iv = (int32_t)v;
    volatile float fr = (float)iv;
    return f2u(fr);
}

static uint64_t do_cvt_d_w(uint32_t v) {
    volatile int32_t iv = (int32_t)v;
    volatile double dr = (double)iv;
    return d2u(dr);
}

static uint32_t do_cvt_s_l(uint64_t v, int rm) {
    set_rm(rm);
    volatile int64_t iv = (int64_t)v;
    volatile float fr = (float)iv;
    return f2u(fr);
}

static uint64_t do_cvt_d_l(uint64_t v, int rm) {
    set_rm(rm);
    volatile int64_t iv = (int64_t)v;
    volatile double dr = (double)iv;
    return d2u(dr);
}

static int do_cmp_s(uint32_t a, uint32_t b, int cond) {
    int a_nan = (((a >> 23) & 0xFFu) == 0xFFu && (a & 0x007FFFFFu) != 0u);
    int b_nan = (((b >> 23) & 0xFFu) == 0xFFu && (b & 0x007FFFFFu) != 0u);
    if (a_nan || b_nan) return (cond & 1) ? 1 : 0;
    volatile float fa = u2f(a), fb = u2f(b);
    int eq = (fa == fb) ? 1 : 0;
    int lt = (fa < fb) ? 1 : 0;
    return (((cond & 2) && eq) || ((cond & 4) && lt)) ? 1 : 0;
}

static int do_cmp_d(uint64_t a, uint64_t b, int cond) {
    int a_nan = (((a >> 52) & 0x7FFull) == 0x7FFull && (a & 0x000FFFFFFFFFFFFFull) != 0ull);
    int b_nan = (((b >> 52) & 0x7FFull) == 0x7FFull && (b & 0x000FFFFFFFFFFFFFull) != 0ull);
    if (a_nan || b_nan) return (cond & 1) ? 1 : 0;
    volatile double da = u2d(a), db = u2d(b);
    int eq = (da == db) ? 1 : 0;
    int lt = (da < db) ? 1 : 0;
    return (((cond & 2) && eq) || ((cond & 4) && lt)) ? 1 : 0;
}

int main(void) {
    char op[32];
    while (scanf("%31s", op) == 1) {
        if (strcmp(op, "add_s") == 0) {
            uint32_t a, b; int rm, fs;
            if (scanf("%x %x %d %d", &a, &b, &rm, &fs) == 4) printf("%08x\n", do_bin_s(0, a, b, rm, fs));
        } else if (strcmp(op, "sub_s") == 0) {
            uint32_t a, b; int rm, fs;
            if (scanf("%x %x %d %d", &a, &b, &rm, &fs) == 4) printf("%08x\n", do_bin_s(1, a, b, rm, fs));
        } else if (strcmp(op, "mul_s") == 0) {
            uint32_t a, b; int rm, fs;
            if (scanf("%x %x %d %d", &a, &b, &rm, &fs) == 4) printf("%08x\n", do_bin_s(2, a, b, rm, fs));
        } else if (strcmp(op, "div_s") == 0) {
            uint32_t a, b; int rm, fs;
            if (scanf("%x %x %d %d", &a, &b, &rm, &fs) == 4) printf("%08x\n", do_bin_s(3, a, b, rm, fs));
        } else if (strcmp(op, "sqrt_s") == 0) {
            uint32_t a; int rm, fs;
            if (scanf("%x %d %d", &a, &rm, &fs) == 3) printf("%08x\n", do_sqrt_s(a, rm, fs));
        } else if (strcmp(op, "abs_s") == 0) {
            uint32_t a;
            if (scanf("%x", &a) == 1) printf("%08x\n", a & 0x7FFFFFFFu);
        } else if (strcmp(op, "neg_s") == 0) {
            uint32_t a;
            if (scanf("%x", &a) == 1) printf("%08x\n", a ^ 0x80000000u);
        } else if (strcmp(op, "add_d") == 0) {
            uint64_t a, b; int rm, fs;
            if (scanf("%" SCNx64 " %" SCNx64 " %d %d", &a, &b, &rm, &fs) == 4) printf("%016" PRIx64 "\n", do_bin_d(0, a, b, rm, fs));
        } else if (strcmp(op, "sub_d") == 0) {
            uint64_t a, b; int rm, fs;
            if (scanf("%" SCNx64 " %" SCNx64 " %d %d", &a, &b, &rm, &fs) == 4) printf("%016" PRIx64 "\n", do_bin_d(1, a, b, rm, fs));
        } else if (strcmp(op, "mul_d") == 0) {
            uint64_t a, b; int rm, fs;
            if (scanf("%" SCNx64 " %" SCNx64 " %d %d", &a, &b, &rm, &fs) == 4) printf("%016" PRIx64 "\n", do_bin_d(2, a, b, rm, fs));
        } else if (strcmp(op, "div_d") == 0) {
            uint64_t a, b; int rm, fs;
            if (scanf("%" SCNx64 " %" SCNx64 " %d %d", &a, &b, &rm, &fs) == 4) printf("%016" PRIx64 "\n", do_bin_d(3, a, b, rm, fs));
        } else if (strcmp(op, "sqrt_d") == 0) {
            uint64_t a; int rm, fs;
            if (scanf("%" SCNx64 " %d %d", &a, &rm, &fs) == 3) printf("%016" PRIx64 "\n", do_sqrt_d(a, rm, fs));
        } else if (strcmp(op, "abs_d") == 0) {
            uint64_t a;
            if (scanf("%" SCNx64, &a) == 1) printf("%016" PRIx64 "\n", a & 0x7FFFFFFFFFFFFFFFull);
        } else if (strcmp(op, "neg_d") == 0) {
            uint64_t a;
            if (scanf("%" SCNx64, &a) == 1) printf("%016" PRIx64 "\n", a ^ 0x8000000000000000ull);
        } else if (strcmp(op, "cvt_s_d") == 0) {
            uint64_t a; int rm, fs;
            if (scanf("%" SCNx64 " %d %d", &a, &rm, &fs) == 3) printf("%08x\n", do_cvt_s_d(a, rm, fs));
        } else if (strcmp(op, "cvt_d_s") == 0) {
            uint32_t a;
            if (scanf("%x", &a) == 1) printf("%016" PRIx64 "\n", do_cvt_d_s(a));
        } else if (strcmp(op, "cvt_w_s") == 0) {
            uint32_t a; int rm;
            if (scanf("%x %d", &a, &rm) == 2) printf("%08x\n", do_cvt_w_s(a, rm));
        } else if (strcmp(op, "trunc_w_s") == 0) {
            uint32_t a;
            if (scanf("%x", &a) == 1) printf("%08x\n", do_cvt_w_s(a, 1));
        } else if (strcmp(op, "round_w_s") == 0) {
            uint32_t a;
            if (scanf("%x", &a) == 1) printf("%08x\n", do_cvt_w_s(a, 0));
        } else if (strcmp(op, "ceil_w_s") == 0) {
            uint32_t a;
            if (scanf("%x", &a) == 1) printf("%08x\n", do_cvt_w_s(a, 2));
        } else if (strcmp(op, "floor_w_s") == 0) {
            uint32_t a;
            if (scanf("%x", &a) == 1) printf("%08x\n", do_cvt_w_s(a, 3));
        } else if (strcmp(op, "cvt_w_d") == 0) {
            uint64_t a; int rm;
            if (scanf("%" SCNx64 " %d", &a, &rm) == 2) printf("%08x\n", do_cvt_w_d(a, rm));
        } else if (strcmp(op, "trunc_w_d") == 0) {
            uint64_t a;
            if (scanf("%" SCNx64, &a) == 1) printf("%08x\n", do_cvt_w_d(a, 1));
        } else if (strcmp(op, "round_w_d") == 0) {
            uint64_t a;
            if (scanf("%" SCNx64, &a) == 1) printf("%08x\n", do_cvt_w_d(a, 0));
        } else if (strcmp(op, "ceil_w_d") == 0) {
            uint64_t a;
            if (scanf("%" SCNx64, &a) == 1) printf("%08x\n", do_cvt_w_d(a, 2));
        } else if (strcmp(op, "floor_w_d") == 0) {
            uint64_t a;
            if (scanf("%" SCNx64, &a) == 1) printf("%08x\n", do_cvt_w_d(a, 3));
        } else if (strcmp(op, "cvt_l_s") == 0) {
            uint32_t a; int rm;
            if (scanf("%x %d", &a, &rm) == 2) printf("%016" PRIx64 "\n", do_cvt_l_s(a, rm));
        } else if (strcmp(op, "trunc_l_s") == 0) {
            uint32_t a;
            if (scanf("%x", &a) == 1) printf("%016" PRIx64 "\n", do_cvt_l_s(a, 1));
        } else if (strcmp(op, "round_l_s") == 0) {
            uint32_t a;
            if (scanf("%x", &a) == 1) printf("%016" PRIx64 "\n", do_cvt_l_s(a, 0));
        } else if (strcmp(op, "ceil_l_s") == 0) {
            uint32_t a;
            if (scanf("%x", &a) == 1) printf("%016" PRIx64 "\n", do_cvt_l_s(a, 2));
        } else if (strcmp(op, "floor_l_s") == 0) {
            uint32_t a;
            if (scanf("%x", &a) == 1) printf("%016" PRIx64 "\n", do_cvt_l_s(a, 3));
        } else if (strcmp(op, "cvt_l_d") == 0) {
            uint64_t a; int rm;
            if (scanf("%" SCNx64 " %d", &a, &rm) == 2) printf("%016" PRIx64 "\n", do_cvt_l_d(a, rm));
        } else if (strcmp(op, "trunc_l_d") == 0) {
            uint64_t a;
            if (scanf("%" SCNx64, &a) == 1) printf("%016" PRIx64 "\n", do_cvt_l_d(a, 1));
        } else if (strcmp(op, "round_l_d") == 0) {
            uint64_t a;
            if (scanf("%" SCNx64, &a) == 1) printf("%016" PRIx64 "\n", do_cvt_l_d(a, 0));
        } else if (strcmp(op, "ceil_l_d") == 0) {
            uint64_t a;
            if (scanf("%" SCNx64, &a) == 1) printf("%016" PRIx64 "\n", do_cvt_l_d(a, 2));
        } else if (strcmp(op, "floor_l_d") == 0) {
            uint64_t a;
            if (scanf("%" SCNx64, &a) == 1) printf("%016" PRIx64 "\n", do_cvt_l_d(a, 3));
        } else if (strcmp(op, "cvt_s_w") == 0) {
            uint32_t v; int rm;
            if (scanf("%x %d", &v, &rm) == 2) printf("%08x\n", do_cvt_s_w(v, rm));
        } else if (strcmp(op, "cvt_d_w") == 0) {
            uint32_t v;
            if (scanf("%x", &v) == 1) printf("%016" PRIx64 "\n", do_cvt_d_w(v));
        } else if (strcmp(op, "cvt_s_l") == 0) {
            uint64_t v; int rm;
            if (scanf("%" SCNx64 " %d", &v, &rm) == 2) printf("%08x\n", do_cvt_s_l(v, rm));
        } else if (strcmp(op, "cvt_d_l") == 0) {
            uint64_t v; int rm;
            if (scanf("%" SCNx64 " %d", &v, &rm) == 2) printf("%016" PRIx64 "\n", do_cvt_d_l(v, rm));
        } else if (strcmp(op, "cmp_s") == 0) {
            uint32_t a, b; int cond;
            if (scanf("%x %x %d", &a, &b, &cond) == 3) printf("%d\n", do_cmp_s(a, b, cond));
        } else if (strcmp(op, "cmp_d") == 0) {
            uint64_t a, b; int cond;
            if (scanf("%" SCNx64 " %" SCNx64 " %d", &a, &b, &cond) == 3) printf("%d\n", do_cmp_d(a, b, cond));
        }
    }
    return 0;
}
