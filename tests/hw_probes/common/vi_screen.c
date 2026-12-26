/*
 * Minimal freestanding 320x240 RGBA5551 NTSC VI framebuffer renderer at
 * uncached KSEG1 0xA010_0000 with compact 5x7 ASCII font.
 *
 * When compiled with -DSILENT_BUILD=1, all VI initialization and drawing
 * become empty no-ops so silent vs instrumented builds can be compared for
 * observer effects while keeping measured assembly kernels byte-identical.
 */
#include "probe_common.h"

#if defined(SILENT_BUILD) && (SILENT_BUILD != 0)

void vi_screen_init(const char *profile_name,
                    uint32_t nonce_hi,
                    uint32_t nonce_lo,
                    uint32_t reset_type,
                    uint32_t ram_bytes) {
    (void)profile_name;
    (void)nonce_hi;
    (void)nonce_lo;
    (void)reset_type;
    (void)ram_bytes;
}

void vi_screen_update_counts(uint32_t total, uint32_t passed, uint32_t failed) {
    (void)total;
    (void)passed;
    (void)failed;
}

void vi_screen_show_mismatch(uint32_t case_id,
                             uint32_t param_idx,
                             uint32_t expected,
                             uint32_t observed,
                             uint32_t aux,
                             uint32_t detail) {
    (void)case_id;
    (void)param_idx;
    (void)expected;
    (void)observed;
    (void)aux;
    (void)detail;
}

void vi_screen_show_done(uint32_t total, uint32_t passed, uint32_t failed, uint32_t cart_ok) {
    (void)total;
    (void)passed;
    (void)failed;
    (void)cart_ok;
}

#else /* !SILENT_BUILD */

#define VI_BASE     ((volatile uint32_t *)0xA4400000u)
#define FB_W        320u
#define FB_H        240u
#define FB_PTR      ((volatile uint16_t *)VI_FB_ADDR)

/* RGBA5551 colors (R[15:11], G[10:6], B[5:1], A[0]) */
#define COL_BG      0x0843u /* dark navy */
#define COL_WHITE   0xFFFFu
#define COL_CYAN    0x07FFu
#define COL_YELLOW  0xFFC1u
#define COL_GREEN   0x07C1u
#define COL_RED     0xF801u
#define COL_GRAY    0x8421u

/* Compact 5x7 font for ASCII 0x20..0x5F (64 glyphs x 5 columns, LSB=top row) */
static const uint8_t g_font5x7[64][5] = {
    {0x00,0x00,0x00,0x00,0x00}, /* ' ' 0x20 */
    {0x00,0x00,0x5F,0x00,0x00}, /* '!' 0x21 */
    {0x00,0x07,0x00,0x07,0x00}, /* '"' 0x22 */
    {0x14,0x7F,0x14,0x7F,0x14}, /* '#' 0x23 */
    {0x24,0x2A,0x7F,0x2A,0x12}, /* '$' 0x24 */
    {0x23,0x13,0x08,0x64,0x62}, /* '%' 0x25 */
    {0x36,0x49,0x55,0x22,0x50}, /* '&' 0x26 */
    {0x00,0x05,0x03,0x00,0x00}, /* ''' 0x27 */
    {0x00,0x1C,0x22,0x41,0x00}, /* '(' 0x28 */
    {0x00,0x41,0x22,0x1C,0x00}, /* ')' 0x29 */
    {0x14,0x08,0x3E,0x08,0x14}, /* '*' 0x2A */
    {0x08,0x08,0x3E,0x08,0x08}, /* '+' 0x2B */
    {0x00,0x50,0x30,0x00,0x00}, /* ',' 0x2C */
    {0x08,0x08,0x08,0x08,0x08}, /* '-' 0x2D */
    {0x00,0x60,0x60,0x00,0x00}, /* '.' 0x2E */
    {0x20,0x10,0x08,0x04,0x02}, /* '/' 0x2F */
    {0x3E,0x51,0x49,0x45,0x3E}, /* '0' 0x30 */
    {0x00,0x42,0x7F,0x40,0x00}, /* '1' 0x31 */
    {0x42,0x61,0x51,0x49,0x46}, /* '2' 0x32 */
    {0x21,0x41,0x45,0x4B,0x31}, /* '3' 0x33 */
    {0x18,0x14,0x12,0x7F,0x10}, /* '4' 0x34 */
    {0x27,0x45,0x45,0x45,0x39}, /* '5' 0x35 */
    {0x3C,0x4A,0x49,0x49,0x30}, /* '6' 0x36 */
    {0x01,0x71,0x09,0x05,0x03}, /* '7' 0x37 */
    {0x36,0x49,0x49,0x49,0x36}, /* '8' 0x38 */
    {0x06,0x49,0x49,0x29,0x1E}, /* '9' 0x39 */
    {0x00,0x36,0x36,0x00,0x00}, /* ':' 0x3A */
    {0x00,0x56,0x36,0x00,0x00}, /* ';' 0x3B */
    {0x08,0x14,0x22,0x41,0x00}, /* '<' 0x3C */
    {0x14,0x14,0x14,0x14,0x14}, /* '=' 0x3D */
    {0x00,0x41,0x22,0x14,0x08}, /* '>' 0x3E */
    {0x02,0x01,0x51,0x09,0x06}, /* '?' 0x3F */
    {0x32,0x49,0x79,0x41,0x3E}, /* '@' 0x40 */
    {0x7E,0x11,0x11,0x11,0x7E}, /* 'A' 0x41 */
    {0x7F,0x49,0x49,0x49,0x36}, /* 'B' 0x42 */
    {0x3E,0x41,0x41,0x41,0x22}, /* 'C' 0x43 */
    {0x7F,0x41,0x41,0x22,0x1C}, /* 'D' 0x44 */
    {0x7F,0x49,0x49,0x49,0x41}, /* 'E' 0x45 */
    {0x7F,0x09,0x09,0x09,0x01}, /* 'F' 0x46 */
    {0x3E,0x41,0x49,0x49,0x7A}, /* 'G' 0x47 */
    {0x7F,0x08,0x08,0x08,0x7F}, /* 'H' 0x48 */
    {0x00,0x41,0x7F,0x41,0x00}, /* 'I' 0x49 */
    {0x20,0x40,0x41,0x3F,0x01}, /* 'J' 0x4A */
    {0x7F,0x08,0x14,0x22,0x41}, /* 'K' 0x4B */
    {0x7F,0x40,0x40,0x40,0x40}, /* 'L' 0x4C */
    {0x7F,0x02,0x0C,0x02,0x7F}, /* 'M' 0x4D */
    {0x7F,0x04,0x08,0x10,0x7F}, /* 'N' 0x4E */
    {0x3E,0x41,0x41,0x41,0x3E}, /* 'O' 0x4F */
    {0x7F,0x09,0x09,0x09,0x06}, /* 'P' 0x50 */
    {0x3E,0x41,0x51,0x21,0x5E}, /* 'Q' 0x51 */
    {0x7F,0x09,0x19,0x29,0x46}, /* 'R' 0x52 */
    {0x46,0x49,0x49,0x49,0x31}, /* 'S' 0x53 */
    {0x01,0x01,0x7F,0x01,0x01}, /* 'T' 0x54 */
    {0x3F,0x40,0x40,0x40,0x3F}, /* 'U' 0x55 */
    {0x1F,0x20,0x40,0x20,0x1F}, /* 'V' 0x56 */
    {0x3F,0x40,0x38,0x40,0x3F}, /* 'W' 0x57 */
    {0x63,0x14,0x08,0x14,0x63}, /* 'X' 0x58 */
    {0x07,0x08,0x70,0x08,0x07}, /* 'Y' 0x59 */
    {0x61,0x51,0x49,0x45,0x43}, /* 'Z' 0x5A */
    {0x00,0x7F,0x41,0x41,0x00}, /* '[' 0x5B */
    {0x02,0x04,0x08,0x10,0x20}, /* '\' 0x5C */
    {0x00,0x41,0x41,0x7F,0x00}, /* ']' 0x5D */
    {0x04,0x02,0x01,0x02,0x04}, /* '^' 0x5E */
    {0x40,0x40,0x40,0x40,0x40}, /* '_' 0x5F */
};

static void fb_fill_rect(uint32_t x, uint32_t y, uint32_t w, uint32_t h, uint16_t color) {
    for (uint32_t dy = 0u; dy < h; dy++) {
        uint32_t py = y + dy;
        if (py >= FB_H) {
            break;
        }
        volatile uint16_t *row = FB_PTR + py * FB_W;
        for (uint32_t dx = 0u; dx < w; dx++) {
            uint32_t px = x + dx;
            if (px >= FB_W) {
                break;
            }
            row[px] = color;
        }
    }
}

static void fb_draw_char(uint32_t x, uint32_t y, char ch, uint16_t fg, uint16_t bg) {
    if (ch >= 'a' && ch <= 'z') {
        ch = (char)(ch - ('a' - 'A'));
    }
    uint32_t idx = (ch >= 0x20 && ch <= 0x5F) ? (uint32_t)(ch - 0x20) : 0u;
    const uint8_t *cols = g_font5x7[idx];

    for (uint32_t row = 0u; row < 7u; row++) {
        uint32_t py = y + row;
        if (py >= FB_H) {
            break;
        }
        volatile uint16_t *dst = FB_PTR + py * FB_W;
        for (uint32_t col = 0u; col < 5u; col++) {
            uint32_t px = x + col;
            if (px < FB_W) {
                dst[px] = ((cols[col] >> row) & 1u) ? fg : bg;
            }
        }
        if (x + 5u < FB_W) {
            dst[x + 5u] = bg;
        }
    }
}

static uint32_t fb_puts(uint32_t x, uint32_t y, const char *s, uint16_t fg, uint16_t bg) {
    while (*s != '\0') {
        fb_draw_char(x, y, *s++, fg, bg);
        x += 6u;
    }
    return x;
}

static uint32_t fb_put_hex32(uint32_t x, uint32_t y, uint32_t v, uint16_t fg, uint16_t bg) {
    static const char hex[] = "0123456789ABCDEF";
    for (int shift = 28; shift >= 0; shift -= 4) {
        fb_draw_char(x, y, hex[(v >> (uint32_t)shift) & 0xFu], fg, bg);
        x += 6u;
    }
    return x;
}

static uint32_t fb_put_dec(uint32_t x, uint32_t y, uint32_t v, uint16_t fg, uint16_t bg) {
    char buf[12];
    uint32_t n = 0u;
    if (v == 0u) {
        fb_draw_char(x, y, '0', fg, bg);
        return x + 6u;
    }
    while (v > 0u && n < sizeof(buf)) {
        buf[n++] = (char)('0' + (v % 10u));
        v /= 10u;
    }
    while (n > 0u) {
        fb_draw_char(x, y, buf[--n], fg, bg);
        x += 6u;
    }
    return x;
}

void vi_screen_init(const char *profile_name,
                    uint32_t nonce_hi,
                    uint32_t nonce_lo,
                    uint32_t reset_type,
                    uint32_t ram_bytes) {
    /* Clear framebuffer before enabling VI scanout */
    fb_fill_rect(0u, 0u, FB_W, FB_H, COL_BG);

    /* Configure NTSC 320x240 RGBA5551 progressive scanout (n64brew / nemu64-test) */
    VI_BASE[0x00 / 4] = 0x0000320Eu; /* VI_STATUS: 16-bit, dither, boost, resample, pix_adv=3 */
    VI_BASE[0x04 / 4] = 0x00100000u; /* VI_ORIGIN: physical 0x0010_0000 */
    VI_BASE[0x08 / 4] = FB_W;        /* VI_WIDTH: 320 */
    VI_BASE[0x0C / 4] = 0x00000002u; /* VI_V_INTR */
    VI_BASE[0x10 / 4] = 0x00000000u; /* VI_CURRENT (clear VI IRQ) */
    VI_BASE[0x14 / 4] = 0x03E52239u; /* VI_BURST / TIMING (NTSC) */
    VI_BASE[0x18 / 4] = 0x0000020Du; /* VI_V_SYNC (NTSC 525) */
    VI_BASE[0x1C / 4] = 0x00000C15u; /* VI_H_SYNC (NTSC) */
    VI_BASE[0x20 / 4] = 0x0C150C15u; /* VI_H_SYNC_LEAP */
    VI_BASE[0x24 / 4] = 0x006C02ECu; /* VI_H_VIDEO */
    VI_BASE[0x28 / 4] = 0x002501FFu; /* VI_V_VIDEO */
    VI_BASE[0x2C / 4] = 0x000E0204u; /* VI_V_BURST */
    VI_BASE[0x30 / 4] = 0x00000200u; /* VI_X_SCALE: 320 / 640 (0.5) */
    VI_BASE[0x34 / 4] = 0x00000400u; /* VI_Y_SCALE: 240 / 240 (1.0) */

    fb_puts(16u, 16u, "RATTLEN64 HW PROBE", COL_CYAN, COL_BG);
    uint32_t x = fb_puts(16u, 30u, "PROFILE: ", COL_GRAY, COL_BG);
    fb_puts(x, 30u, profile_name, COL_WHITE, COL_BG);

    x = fb_puts(16u, 42u, "NONCE:   ", COL_GRAY, COL_BG);
    x = fb_put_hex32(x, 42u, nonce_hi, COL_YELLOW, COL_BG);
    fb_put_hex32(x, 42u, nonce_lo, COL_YELLOW, COL_BG);

    x = fb_puts(16u, 54u, "RESET:   ", COL_GRAY, COL_BG);
    x = fb_put_dec(x, 54u, reset_type, COL_WHITE, COL_BG);
    x = fb_puts(x + 12u, 54u, "RAM: ", COL_GRAY, COL_BG);
    x = fb_put_dec(x, 54u, ram_bytes >> 20, COL_WHITE, COL_BG);
    fb_puts(x, 54u, "MB", COL_WHITE, COL_BG);
}

void vi_screen_update_counts(uint32_t total, uint32_t passed, uint32_t failed) {
    fb_fill_rect(16u, 72u, 288u, 10u, COL_BG);
    uint32_t x = fb_puts(16u, 72u, "TOTAL=", COL_GRAY, COL_BG);
    x = fb_put_dec(x, 72u, total, COL_WHITE, COL_BG);
    x = fb_puts(x + 12u, 72u, "PASS=", COL_GRAY, COL_BG);
    x = fb_put_dec(x, 72u, passed, COL_GREEN, COL_BG);
    x = fb_puts(x + 12u, 72u, "FAIL=", COL_GRAY, COL_BG);
    fb_put_dec(x, 72u, failed, failed ? COL_RED : COL_GREEN, COL_BG);
}

void vi_screen_show_mismatch(uint32_t case_id,
                             uint32_t param_idx,
                             uint32_t expected,
                             uint32_t observed,
                             uint32_t aux,
                             uint32_t detail) {
    fb_fill_rect(16u, 96u, 288u, 110u, COL_BG);
    fb_puts(16u, 96u, "MISMATCH - FAIL FAST STOP", COL_RED, COL_BG);

    uint32_t x = fb_puts(16u, 112u, "CASE=", COL_GRAY, COL_BG);
    x = fb_put_dec(x, 112u, case_id, COL_YELLOW, COL_BG);
    x = fb_puts(x + 12u, 112u, "PARAM=", COL_GRAY, COL_BG);
    fb_put_dec(x, 112u, param_idx, COL_YELLOW, COL_BG);

    x = fb_puts(16u, 126u, "EXP=0X", COL_GRAY, COL_BG);
    fb_put_hex32(x, 126u, expected, COL_WHITE, COL_BG);

    x = fb_puts(16u, 138u, "OBS=0X", COL_GRAY, COL_BG);
    fb_put_hex32(x, 138u, observed, COL_RED, COL_BG);

    x = fb_puts(16u, 152u, "AUX=0X", COL_GRAY, COL_BG);
    fb_put_hex32(x, 152u, aux, COL_CYAN, COL_BG);

    x = fb_puts(16u, 164u, "DET=0X", COL_GRAY, COL_BG);
    fb_put_hex32(x, 164u, detail, COL_CYAN, COL_BG);

    fb_puts(16u, 184u, "N64P COMMITTED - HALTED", COL_YELLOW, COL_BG);
}

void vi_screen_show_done(uint32_t total, uint32_t passed, uint32_t failed, uint32_t cart_ok) {
    vi_screen_update_counts(total, passed, failed);
    fb_fill_rect(16u, 184u, 288u, 24u, COL_BG);
    if (failed == 0u) {
        fb_puts(16u, 184u, "DONE: ALL PASS / RECORDED", COL_GREEN, COL_BG);
    } else {
        fb_puts(16u, 184u, "DONE: MISMATCHES RECORDED", COL_RED, COL_BG);
    }
    uint32_t x = fb_puts(16u, 198u, "N64P PUB=", COL_GRAY, COL_BG);
    fb_puts(x, 198u, cart_ok ? "OK" : "NO_CART_OR_ZERO_NONCE", cart_ok ? COL_GREEN : COL_YELLOW, COL_BG);
}

#endif /* !SILENT_BUILD */
