/*
 * Freestanding C driver for rattlen64 C01-C10 Hardware Coherence & VR4300i
 * Silicon Litmus ROM (`rattlen64_litmus_c01_c10.z64`).
 *
 * - Runs C01-C10 handwritten MIPS assembly kernels in order.
 * - Writes structured big-endian LITM/v1 result record to:
 *     1. Uncached KSEG1 RDRAM mailbox at 0xA03F_F000 (512 B)
 *     2. SummerCart64 Cart SDRAM scratch mirror at 0xB3F0_0000 (PI 0x13F0_0000,
 *        for real N64 `sc64deployer dump 0x03F00000 0x200` with rom-write on)
 * - Echoes optional host-written 64-bit random nonce from 0xB3F0_0FC0..0xB3F0_0FC7.
 * - Streams human- and machine-readable ASCII lines to IS-Viewer
 *   (buffer 0xB3FF_0020, write-len trigger 0xB3FF_0014, compatible with
 *   rattlen64, SummerCart64 v2.20.2, and ares).
 */
#include <stdint.h>

#define PI_STATUS_REG    (*(volatile uint32_t *)0xA4600010u)
#define PI_BUSY_MASK     0x00000003u

#define ISV_MAGIC_REG    (*(volatile uint32_t *)0xB3FF0000u)
#define ISV_WRITE_LEN    (*(volatile uint32_t *)0xB3FF0014u)
#define ISV_BUF_BASE     ((volatile uint32_t *)0xB3FF0020u)
#define ISV_MAX_CHUNK    256u

#define RDRAM_MAILBOX    ((volatile uint32_t *)0xA03FF000u)
#define SC64_MAILBOX     ((volatile uint32_t *)0xB3F00000u)
#define SC64_NONCE_HI    (*(volatile uint32_t *)0xB3F00FC0u)
#define SC64_NONCE_LO    (*(volatile uint32_t *)0xB3F00FC4u)

#define LITM_MAGIC       0x4C49544Du /* "LITM" */
#define LITM_VERSION     1u
#define LITM_NUM_TESTS   10u
#define LITM_HDR_WORDS   16u
#define LITM_TEST_WORDS  10u
#define LITM_TOTAL_WORDS (LITM_HDR_WORDS + LITM_NUM_TESTS * LITM_TEST_WORDS) /* 116 words = 464 B */

typedef struct {
    uint32_t test_id;
    uint32_t passed;
    uint32_t obs[8];
} LitmusTestResult;

extern uint32_t litmus_emux_detect(void);
extern uint32_t litmus_read_prid(void);
extern uint32_t litmus_read_fcr0(void);
extern uint32_t litmus_read_count(void);

extern void litmus_c01(LitmusTestResult *out);
extern void litmus_c02(LitmusTestResult *out);
extern void litmus_c03(LitmusTestResult *out);
extern void litmus_c04(LitmusTestResult *out);
extern void litmus_c05(LitmusTestResult *out);
extern void litmus_c06(LitmusTestResult *out);
extern void litmus_c07(LitmusTestResult *out);
extern void litmus_c08(LitmusTestResult *out);
extern void litmus_c09(LitmusTestResult *out);
extern void litmus_c10(LitmusTestResult *out);

typedef void (*litmus_fn_t)(LitmusTestResult *);

static const litmus_fn_t g_tests[LITM_NUM_TESTS] = {
    litmus_c01, litmus_c02, litmus_c03, litmus_c04, litmus_c05,
    litmus_c06, litmus_c07, litmus_c08, litmus_c09, litmus_c10,
};

static const char *const g_names[LITM_NUM_TESTS] = {
    "C01", "C02", "C03", "C04", "C05",
    "C06", "C07", "C08", "C09", "C10",
};

static inline int pi_wait_idle(void) {
    uint32_t spins = 200000u;
    while ((PI_STATUS_REG & PI_BUSY_MASK) != 0u && spins > 0u) {
        spins--;
    }
    return spins > 0u;
}

static uint32_t pi_read32(volatile uint32_t *addr) {
    (void)pi_wait_idle();
    return *addr;
}

static int pi_write32_verify(volatile uint32_t *addr, uint32_t val, int verify) {
    if (!pi_wait_idle()) {
        return 0;
    }
    *addr = val;
    if (!verify) {
        return 1;
    }
    if (!pi_wait_idle()) {
        return 0;
    }
    return (*addr == val) ? 1 : 0;
}

/* Pack ASCII bytes into big-endian 32-bit words at IS-Viewer 0xB3FF_0020 and
 * trigger flush via 0xB3FF_0014. */
static void isv_write(const char *s, uint32_t len) {
    uint32_t pos = 0u;
    while (pos < len) {
        uint32_t chunk = len - pos;
        if (chunk > ISV_MAX_CHUNK) {
            chunk = ISV_MAX_CHUNK;
        }
        uint32_t words = (chunk + 3u) >> 2;
        for (uint32_t w = 0u; w < words; w++) {
            uint32_t v = 0u;
            for (uint32_t b = 0u; b < 4u; b++) {
                uint32_t idx = pos + (w << 2) + b;
                uint32_t ch = (idx < pos + chunk) ? (uint8_t)s[idx] : 0u;
                v |= ch << (24u - (b << 3));
            }
            (void)pi_wait_idle();
            ISV_BUF_BASE[w] = v;
        }
        (void)pi_wait_idle();
        ISV_WRITE_LEN = chunk;
        pos += chunk;
    }
}

/* Tiny freestanding string formatting buffer (zero libc dependency) */
typedef struct {
    char buf[256];
    uint32_t len;
} LineBuf;

static void lb_reset(LineBuf *lb) {
    lb->len = 0u;
}

static void lb_putc(LineBuf *lb, char c) {
    if (lb->len < sizeof(lb->buf)) {
        lb->buf[lb->len++] = c;
    }
}

static void lb_puts(LineBuf *lb, const char *s) {
    while (*s != '\0') {
        lb_putc(lb, *s++);
    }
}

static void lb_hex32(LineBuf *lb, uint32_t v) {
    static const char hex[] = "0123456789ABCDEF";
    for (int shift = 28; shift >= 0; shift -= 4) {
        lb_putc(lb, hex[(v >> (uint32_t)shift) & 0xFu]);
    }
}

static void lb_dec(LineBuf *lb, uint32_t v) {
    char tmp[12];
    uint32_t n = 0u;
    if (v == 0u) {
        lb_putc(lb, '0');
        return;
    }
    while (v > 0u && n < sizeof(tmp)) {
        tmp[n++] = (char)('0' + (v % 10u));
        v /= 10u;
    }
    while (n > 0u) {
        lb_putc(lb, tmp[--n]);
    }
}

static void lb_flush_isv(LineBuf *lb) {
    lb_putc(lb, '\n');
    isv_write(lb->buf, lb->len);
    lb_reset(lb);
}

/* Reflected IEEE 802.3 CRC-32 (matches Python zlib.crc32) */
static uint32_t crc32_update_be32(uint32_t crc, uint32_t w) {
    for (int shift = 24; shift >= 0; shift -= 8) {
        uint32_t byte = (w >> (uint32_t)shift) & 0xFFu;
        crc ^= byte;
        for (int b = 0; b < 8; b++) {
            if ((crc & 1u) != 0u) {
                crc = (crc >> 1) ^ 0xEDB88320u;
            } else {
                crc >>= 1;
            }
        }
    }
    return crc;
}

static uint32_t g_words[128]; /* 512 bytes big-endian mailbox staging image */

void litmus_main(uint32_t boot_status) {
    LitmusTestResult results[LITM_NUM_TESTS];
    LineBuf lb;

    uint32_t prid = litmus_read_prid();
    uint32_t fcr0 = litmus_read_fcr0();
    uint32_t emux_caps = litmus_emux_detect();
    uint32_t nonce_hi = pi_read32(&SC64_NONCE_HI);
    uint32_t nonce_lo = pi_read32(&SC64_NONCE_LO);
    uint32_t count_start = litmus_read_count();

    /* Standard IS-Viewer magic initialization (harmless on rattlen64, useful on SC64) */
    (void)pi_wait_idle();
    ISV_MAGIC_REG = 0x49533634u; /* "IS64" */

    /* Invalidate RDRAM mailbox magic before starting */
    RDRAM_MAILBOX[0] = 0u;

    lb_reset(&lb);
    lb_puts(&lb, "LITM/v1 START PRId=");
    lb_hex32(&lb, prid);
    lb_puts(&lb, " FCR0=");
    lb_hex32(&lb, fcr0);
    lb_puts(&lb, " STATUS=");
    lb_hex32(&lb, boot_status);
    lb_puts(&lb, " NONCE=");
    lb_hex32(&lb, nonce_hi);
    lb_hex32(&lb, nonce_lo);
    lb_flush_isv(&lb);

    uint32_t pass_count = 0u;
    uint32_t pass_mask = 0u;
    uint32_t fail_mask = 0u;

    for (uint32_t i = 0u; i < LITM_NUM_TESTS; i++) {
        results[i].test_id = i + 1u;
        results[i].passed = 0u;
        for (uint32_t k = 0u; k < 8u; k++) {
            results[i].obs[k] = 0u;
        }

        g_tests[i](&results[i]);

        if (results[i].passed != 0u) {
            pass_count++;
            pass_mask |= (1u << i);
        } else {
            fail_mask |= (1u << i);
        }

        lb_reset(&lb);
        lb_puts(&lb, g_names[i]);
        lb_puts(&lb, results[i].passed ? " PASS" : " FAIL");
        uint32_t n_obs = (i == 6u || i == 7u || i == 9u) ? 8u :
                         (i == 3u || i == 8u) ? 4u :
                         (i == 4u || i == 5u) ? 3u : 2u;
        for (uint32_t k = 0u; k < n_obs; k++) {
            lb_puts(&lb, " o");
            lb_dec(&lb, k);
            lb_putc(&lb, '=');
            lb_hex32(&lb, results[i].obs[k]);
        }
        lb_flush_isv(&lb);
    }

    uint32_t count_end = litmus_read_count();

    /* Assemble 512-byte big-endian LITM/v1 mailbox image */
    for (uint32_t i = 0u; i < 128u; i++) {
        g_words[i] = 0u;
    }
    g_words[0]  = 0u; /* magic written LAST */
    g_words[1]  = LITM_VERSION;
    g_words[2]  = LITM_NUM_TESTS;
    g_words[3]  = pass_count;
    g_words[4]  = pass_mask;
    g_words[5]  = fail_mask;
    g_words[6]  = nonce_hi;
    g_words[7]  = nonce_lo;
    g_words[8]  = prid;
    g_words[9]  = fcr0;
    g_words[10] = boot_status;
    g_words[11] = count_start;
    g_words[12] = count_end;
    g_words[13] = emux_caps;
    g_words[14] = 0u; /* sc64_pokefail filled below */
    g_words[15] = 0u; /* crc32 filled below */

    for (uint32_t i = 0u; i < LITM_NUM_TESTS; i++) {
        uint32_t base = LITM_HDR_WORDS + i * LITM_TEST_WORDS;
        g_words[base + 0u] = results[i].test_id;
        g_words[base + 1u] = results[i].passed;
        for (uint32_t k = 0u; k < 8u; k++) {
            g_words[base + 2u + k] = results[i].obs[k];
        }
    }

    /* Probe SC64 SDRAM writability only on real hardware (emux_caps == 0) */
    uint32_t sc64_pokefail = 0u;
    if (emux_caps == 0u) {
        (void)pi_write32_verify(&SC64_MAILBOX[0], 0u, 0);
        if (!pi_write32_verify(&SC64_MAILBOX[1], LITM_VERSION, 1)) {
            sc64_pokefail = 1u;
        }
    }
    g_words[14] = sc64_pokefail;

    /* Compute IEEE CRC-32 over words [1..14] and [16..LITM_TOTAL_WORDS-1] */
    uint32_t crc = 0xFFFFFFFFu;
    for (uint32_t i = 1u; i < 15u; i++) {
        crc = crc32_update_be32(crc, g_words[i]);
    }
    for (uint32_t i = LITM_HDR_WORDS; i < LITM_TOTAL_WORDS; i++) {
        crc = crc32_update_be32(crc, g_words[i]);
    }
    crc ^= 0xFFFFFFFFu;
    g_words[15] = crc;

    /* 1. Publish to uncached KSEG1 RDRAM mailbox 0xA03F_F000 (magic LAST) */
    for (uint32_t i = 1u; i < 128u; i++) {
        RDRAM_MAILBOX[i] = g_words[i];
    }
    RDRAM_MAILBOX[0] = LITM_MAGIC;

    /* 2. Mirror to SC64 Cart SDRAM scratch 0xB3F0_0000 (magic LAST) */
    if (emux_caps == 0u) {
        for (uint32_t i = 1u; i < LITM_TOTAL_WORDS; i++) {
            if (!pi_write32_verify(&SC64_MAILBOX[i], g_words[i], 0)) {
                sc64_pokefail = 1u;
            }
        }
        if (sc64_pokefail == 0u) {
            (void)pi_write32_verify(&SC64_MAILBOX[0], LITM_MAGIC, 0);
        }
    }

    lb_reset(&lb);
    lb_puts(&lb, "LITM/v1 DONE PASS=");
    lb_dec(&lb, pass_count);
    lb_putc(&lb, '/');
    lb_dec(&lb, LITM_NUM_TESTS);
    lb_puts(&lb, " MASK=");
    lb_hex32(&lb, pass_mask);
    lb_puts(&lb, " CRC=");
    lb_hex32(&lb, crc);
    lb_puts(&lb, " SC64FAIL=");
    lb_dec(&lb, sc64_pokefail);
    lb_flush_isv(&lb);
}
