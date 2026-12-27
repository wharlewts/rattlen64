#!/usr/bin/env python3
"""Build standalone bare-metal N64 `.z64` ROMs from upstream `rasky/n64-systembench`.

Compiles the unmodified upstream `src/main.c` (all 35 hardware timing benchmarks)
plus 5 subsystem-isolated slice ROMs (`rdram`, `rcp_io`, `pi`, `si_joybus`, `rsp`)
using `mips-linux-gnu-gcc` (`-march=vr4300 -mabi=32 -EB -msoft-float`), a minimal
freestanding libdragon shim streaming `debugf(...)` to IS-Viewer (`0xB3FF_0020` /
`0xB3FF_0014`), a clean MIPS IPL3 loader at offset `0x40..0x1000`, and an exact
CIC-6102 ROM header checksum.

Each ROM terminates cleanly after printing `"Benchmarks done\\n"` by:
  1. Writing magic sentinel `0x53595342` ("SYSB") + summary counts to `0xA03F_FF00`,
  2. Executing EMUX `XIOCTL_EXIT` (`0x4200_006C`) for `nemu64_runner`, and
  3. Entering a `j .; nop` self-loop for `rom_runner`.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path


# ---------------------------------------------------------------------------
# Pure-Python CIC-6102 N64 ROM Checksum (matches libdragon/chksum64)
# ---------------------------------------------------------------------------
def rol32(v: int, b: int) -> int:
    v &= 0xFFFFFFFF
    return ((v << b) | (v >> (32 - b))) & 0xFFFFFFFF


def compute_cic6102_crc(rom: bytearray) -> tuple[int, int]:
    seed = 0xF8CA4DDC
    t1 = t2 = t3 = t4 = t5 = t6 = seed
    end = min(len(rom), 0x101000)
    for i in range(0x1000, end, 4):
        d = struct.unpack_from(">I", rom, i)[0]
        if ((t6 + d) & 0xFFFFFFFF) < t6:
            t4 = (t4 + 1) & 0xFFFFFFFF
        t6 = (t6 + d) & 0xFFFFFFFF
        t3 ^= d
        r = rol32(d, d & 0x1F)
        t5 = (t5 + r) & 0xFFFFFFFF
        if t2 > d:
            t2 ^= r
        else:
            t2 ^= t6 ^ d
        t1 = (t1 + (t5 ^ d)) & 0xFFFFFFFF
    crc1 = (t6 ^ t4 ^ t3) & 0xFFFFFFFF
    crc2 = (t5 ^ t2 ^ t1) & 0xFFFFFFFF
    return crc1, crc2


def patch_n64_header(rom: bytearray, title: str, boot_pc: int = 0x80001000) -> None:
    # Standard Big-Endian .z64 header (64 bytes)
    rom[0:4] = b"\x80\x37\x12\x40"
    struct.pack_into(">I", rom, 0x04, 0x0000000F)  # ClockRate
    struct.pack_into(">I", rom, 0x08, boot_pc)     # Entry point (PC)
    struct.pack_into(">I", rom, 0x0C, 0x00001444)  # Release
    # Title at 0x20..0x34 (20 bytes, space-padded)
    tbytes = title.encode("ascii", errors="replace")[:20].ljust(20, b" ")
    rom[0x20:0x34] = tbytes
    rom[0x3B:0x40] = b"NSBE\x00"
    crc1, crc2 = compute_cic6102_crc(rom)
    struct.pack_into(">II", rom, 0x10, crc1, crc2)


# ---------------------------------------------------------------------------
# Minimal MIPS IPL3 loader (assembled for 0xA400_0040, padded to 4032 bytes)
# Copies 0x100000 bytes from cart 0x1000_1000 to RDRAM 0x0000_1000 via PI DMA,
# initializes COP0/stack, and jumps to 0x8000_1000.
# ---------------------------------------------------------------------------
IPL3_ASM = r"""
    .set noreorder
    .set noat
    .globl _ipl3_start
_ipl3_start:
    lui   $a0, 0xA460           # PI_BASE = 0xA460_0000
    li    $v0, 0x00001000       # RDRAM dest = 0x0000_1000
    sw    $v0, 0x00($a0)        # PI_DRAM_ADDR
    li    $v0, 0x10001000       # Cart src = 0x1000_1000
    sw    $v0, 0x04($a0)        # PI_CART_ADDR
    li    $v0, 0x000FFFFF       # 1 MiB - 1
    sw    $v0, 0x0C($a0)        # PI_WR_LEN (triggers PI DMA)
1:
    lw    $v0, 0x10($a0)        # PI_STATUS
    andi  $v0, $v0, 3
    bnez  $v0, 1b
    nop
    # Standard post-IPL3 SP & jump to 0x8000_1000
    li    $sp, 0x803F0000
    li    $t1, 0x80001000
    jr    $t1
    nop
"""

CRT0_ASM = r"""
    .set noreorder
    .set noat
    .section .text.boot, "ax"
    .globl _start
_start:
    # Enable CU0 | CU1 | FR=1 | KX | SX | UX in COP0 Status, clear ERL/EXL/IE
    li    $t0, 0x340000E0
    mtc0  $t0, $12
    nop
    nop
    # Set FCSR = FS (flush-to-zero, all trap enables = 0)
    lui   $t0, 0x0100
    ctc1  $t0, $31
    nop
    # Set 16-byte aligned stack at 0x803F0000 (safe in 4MB & 8MB RDRAM)
    li    $sp, 0x803F0000
    li    $gp, 0
    # Zero .bss using 64-bit stores (8x faster than sw)
    la    $t0, __bss_start
    la    $t1, __bss_end
1:
    sltu  $t2, $t0, $t1
    beqz  $t2, 2f
    nop
    sd    $zero, 0($t0)
    sd    $zero, 8($t0)
    addiu $t0, $t0, 16
    b     1b
    nop
2:
    jal   main
    nop
    # Fallback clean exit if main() returns
    jal   sysbench_finish
    nop
3:
    j     3b
    nop
"""

LINKER_LD = r"""
OUTPUT_ARCH(mips)
ENTRY(_start)
SECTIONS {
    . = 0x80001000;
    .text : {
        *(.text.boot)
        *(.text .text.*)
    }
    .rodata : ALIGN(8) {
        *(.rodata .rodata.*)
    }
    .data : ALIGN(8) {
        *(.data .data.*)
    }
    .sdata : ALIGN(8) {
        *(.sdata .sdata.*)
    }
    . = ALIGN(16);
    __bss_start = .;
    .sbss (NOLOAD) : {
        *(.sbss .sbss.*)
    }
    .bss (NOLOAD) : ALIGN(64) {
        *(.bss .bss.* COMMON)
    }
    . = ALIGN(16);
    __bss_end = .;
    /DISCARD/ : {
        *(.MIPS.abiflags)
        *(.reginfo)
        *(.comment)
        *(.pdr)
        *(.mdebug.*)
        *(.eh_frame)
    }
}
"""

REGSINTERNAL_H = r"""
#ifndef SYSBENCH_REGSINTERNAL_H
#define SYSBENCH_REGSINTERNAL_H
#include <stdint.h>

struct VI_regs_s {
    uint32_t control;
    uint32_t origin;
    uint32_t width;
    uint32_t v_intr;
    uint32_t v_current;
    uint32_t timing;
    uint32_t v_sync;
    uint32_t h_sync;
};

struct PI_regs_s {
    volatile void *ram_address;
    uint32_t pi_address;
    uint32_t read_length;
    uint32_t write_length;
    uint32_t status;
};

struct SI_regs_s {
    volatile void *DRAM_addr;
    volatile void *PIF_addr_read;
    uint32_t reserved0;
    uint32_t reserved1;
    volatile void *PIF_addr_write;
    uint32_t reserved2;
    uint32_t status;
};

#define PI_STATUS_DMA_BUSY (1u << 0)
#define PI_STATUS_IO_BUSY  (1u << 1)

#endif
"""

STDIO_H = r"""
#ifndef SYSBENCH_STDIO_H
#define SYSBENCH_STDIO_H
#include <stdarg.h>
#include <stddef.h>
#include <stdint.h>
int sprintf(char *buf, const char *fmt, ...);
int snprintf(char *buf, size_t size, const char *fmt, ...);
int vsnprintf(char *buf, size_t size, const char *fmt, va_list ap);
#endif
"""

STDALIGN_H = r"""
#ifndef SYSBENCH_STDALIGN_H
#define SYSBENCH_STDALIGN_H
#define alignas _Alignas
#define alignof _Alignof
#endif
"""

LIBDRAGON_H = r"""
#ifndef SYSBENCH_LIBDRAGON_H
#define SYSBENCH_LIBDRAGON_H

#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdarg.h>

#define CPU_FREQUENCY 93750000ULL
#define RCP_FREQUENCY 62500000ULL

#define MEMORY_BARRIER() asm volatile("" ::: "memory")

static inline uint32_t TICKS_READ(void) {
    uint32_t c;
    asm volatile("mfc0 %0, $9" : "=r"(c));
    return c;
}

static inline uint32_t TICKS_DISTANCE(uint32_t t0, uint32_t t1) {
    return (uint32_t)(t1 - t0);
}

static inline void *UncachedAddr(const void *p) {
    return (void *)(((uintptr_t)p) | 0x20000000UL);
}

static inline void disable_interrupts(void) {
    uint32_t sr;
    asm volatile("mfc0 %0, $12" : "=r"(sr));
    sr &= ~1u;
    asm volatile("mtc0 %0, $12; nop; nop" :: "r"(sr));
}

static inline void enable_interrupts(void) {
    uint32_t sr;
    asm volatile("mfc0 %0, $12" : "=r"(sr));
    sr |= 1u;
    asm volatile("mtc0 %0, $12; nop; nop" :: "r"(sr));
}

typedef struct {
    const uint32_t *code;
    uint32_t code_words;
    const uint32_t *data;
    uint32_t data_words;
} rsp_ucode_t;

#define DEFINE_RSP_UCODE(name) extern rsp_ucode_t name

void rsp_init(void);
void rsp_load(const rsp_ucode_t *ucode);
void rsp_run_async(void);
void register_SP_handler(void (*fn)(void));
void unregister_SP_handler(void (*fn)(void));

void debug_init_isviewer(void);
void debug_init_usblog(void);
void debugf(const char *fmt, ...);

void sysbench_finish(void);

/* Display & controller shims: display_init() terminates cleanly in headless mode */
typedef int display_context_t;
#define RESOLUTION_640x240 0
#define DEPTH_32_BPP       0
#define GAMMA_NONE         0
#define ANTIALIAS_RESAMPLE 0

struct controller_pad {
    int start, L, R;
};
struct controller_data {
    struct controller_pad c[4];
};

static inline int sys_bbplayer(void) { return 0; }
static inline void controller_init(void) {}
static inline void controller_scan(void) {}
static inline struct controller_data get_keys_down(void) {
    struct controller_data d = {{{0, 0, 0}}};
    return d;
}
static inline void display_init(int r, int d, int b, int g, int a) {
    (void)r; (void)d; (void)b; (void)g; (void)a;
    sysbench_finish();
}
static inline display_context_t display_lock(void) { return 1; }
static inline void display_show(display_context_t d) { (void)d; sysbench_finish(); }
static inline void graphics_fill_screen(display_context_t d, uint32_t c) { (void)d; (void)c; }
static inline void graphics_set_color(uint32_t f, uint32_t b) { (void)f; (void)b; }
static inline void graphics_draw_text(display_context_t d, int x, int y, const char *s) {
    (void)d; (void)x; (void)y; (void)s;
}

#endif
"""

SHIM_C = r"""
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdarg.h>
#include <libdragon.h>

/* IS-Viewer MMIO (physical 0x13FF_0000 -> KSEG1 0xB3FF_0000) */
#define ISV_MAGIC     (*(volatile uint32_t *)0xB3FF0000u)
#define ISV_WRITE_LEN (*(volatile uint32_t *)0xB3FF0014u)
#define ISV_BUF_BASE  ((volatile uint8_t *)0xB3FF0020u)

/* Sentinel in RDRAM (KSEG1 0xA03F_FF00) */
#define SYSB_SENTINEL ((volatile uint32_t *)0xA03FFF00u)

/* SP MMIO */
#define SP_MEM_ADDR   (*(volatile uint32_t *)0xA4040000u)
#define SP_DRAM_ADDR  (*(volatile uint32_t *)0xA4040004u)
#define SP_RD_LEN     (*(volatile uint32_t *)0xA4040008u)
#define SP_WR_LEN     (*(volatile uint32_t *)0xA404000Cu)
#define SP_STATUS     (*(volatile uint32_t *)0xA4040010u)
#define SP_DMA_BUSY   (*(volatile uint32_t *)0xA4040018u)
#define SP_SEMAPHORE  (*(volatile uint32_t *)0xA404001Cu)
#define SP_PC         (*(volatile uint32_t *)0xA4080000u)
#define SP_DMEM       ((volatile uint32_t *)0xA4000000u)
#define SP_IMEM       ((volatile uint32_t *)0xA4001000u)

/* Assembled upstream src/rsp_bench.S microcode (MIPS RSP instructions):
 *   0x00: mfc0 t0, $12 (DP_CLOCK)        -> 0x40086000
 *   0x04: mfc0 v1, $7  (SP_SEMAPHORE)    -> 0x40033800
 *   0x08: lui  a1, 0x0020                -> 0x3C050020 (or overridden for quick test)
 *   0x0C: bltz a1, +16 (to 0x20)         -> 0x04A00004
 *   0x10: mfc0 v1, $7  (delay slot)      -> 0x40033800
 *   0x14: bne  v1, zero, -12 (to 0x0C)   -> 0x1460FFFD
 *   0x18: addi a1, a1, -1 (delay slot)   -> 0x20A5FFFF
 *   0x1C: nop                            -> 0x00000000
 *   0x20: mfc0 t1, $12 (DP_CLOCK)        -> 0x40096000
 *   0x24: sw   t0, 0(zero)               -> 0xAC080000
 *   0x28: sw   t1, 4(zero)               -> 0xAC090004
 *   0x2C: break                          -> 0x0000000D
 *   0x30: nop                            -> 0x00000000
 */
static const uint32_t rsp_bench_code[] = {
    0x40086000u,
    0x40033800u,
    0x3C050020u,
    0x04A00004u,
    0x40033800u,
    0x1460FFFDu,
    0x20A5FFFFu,
    0x00000000u,
    0x40096000u,
    0xAC080000u,
    0xAC090004u,
    0x0000000Du,
    0x00000000u,
};
static const uint32_t rsp_bench_data[2] = { 0u, 0u };

rsp_ucode_t rsp_bench = {
    rsp_bench_code,
    (uint32_t)(sizeof(rsp_bench_code) / sizeof(rsp_bench_code[0])),
    rsp_bench_data,
    2u,
};

static void (*g_sp_handler)(void) = 0;

void rsp_init(void) {
    /* Halt RSP, clear broke, clear interrupt */
    SP_STATUS = 0x0000000Au;
    SP_SEMAPHORE = 0u;
}

void rsp_load(const rsp_ucode_t *ucode) {
    SP_STATUS = 0x0000000Au;
    for (uint32_t i = 0; i < ucode->data_words; i++) {
        SP_DMEM[i] = ucode->data[i];
    }
    for (uint32_t i = 0; i < ucode->code_words; i++) {
        SP_IMEM[i] = ucode->code[i];
    }
    SP_PC = 0u;
}

void rsp_run_async(void) {
    SP_SEMAPHORE = 0u;
    /* SP_STATUS writes use commands, not the state bits returned by reads.
     * CLR_HALT | CLR_BROKE | CLR_SSTEP | SET_INTR_BREAK.
     * https://n64brew.dev/wiki/Reality_Signal_Processor/Interface */
    SP_STATUS = 0x00000125u;
    /* Poll until RSP halts (supports environments without SP IRQ wiring) */
    while ((SP_STATUS & 1u) == 0u) {}
    if (g_sp_handler) {
        g_sp_handler();
    }
}

void register_SP_handler(void (*fn)(void)) { g_sp_handler = fn; }
void unregister_SP_handler(void (*fn)(void)) { (void)fn; g_sp_handler = 0; }

static void isv_write(const char *s, size_t len) {
    while (len > 0) {
        size_t chunk = len > 256 ? 256 : len;
        for (size_t i = 0; i < chunk; i++) {
            ISV_BUF_BASE[i] = (uint8_t)s[i];
        }
        ISV_WRITE_LEN = (uint32_t)chunk;
        s += chunk;
        len -= chunk;
    }
}

void debug_init_isviewer(void) {
    ISV_MAGIC = 0x49533634u; /* "IS64" */
}

void debug_init_usblog(void) {}

static void put_ch(char *buf, size_t size, size_t *pos, char c) {
    if (*pos + 1 < size) {
        buf[*pos] = c;
    }
    (*pos)++;
}

static void put_padded(char *buf, size_t size, size_t *pos, const char *s, size_t slen, int width, bool zero_pad) {
    int pad = width - (int)slen;
    char pchar = zero_pad ? '0' : ' ';
    if (zero_pad && slen > 0 && (s[0] == '-' || s[0] == '+')) {
        put_ch(buf, size, pos, s[0]);
        s++;
        slen--;
    }
    while (pad-- > 0) {
        put_ch(buf, size, pos, pchar);
    }
    for (size_t i = 0; i < slen; i++) {
        put_ch(buf, size, pos, s[i]);
    }
}

static size_t fmt_u64(char *tmp, uint64_t v) {
    char rev[32];
    size_t n = 0;
    if (v == 0) {
        tmp[0] = '0';
        return 1;
    }
    while (v > 0) {
        rev[n++] = (char)('0' + (v % 10u));
        v /= 10u;
    }
    for (size_t i = 0; i < n; i++) {
        tmp[i] = rev[n - 1 - i];
    }
    return n;
}

int vsnprintf(char *buf, size_t size, const char *fmt, va_list ap) {
    size_t pos = 0;
    for (const char *p = fmt; *p; p++) {
        if (*p != '%') {
            put_ch(buf, size, &pos, *p);
            continue;
        }
        p++;
        bool force_plus = false;
        bool zero_pad = false;
        while (*p == '+' || *p == '0' || *p == ' ' || *p == '-') {
            if (*p == '+') force_plus = true;
            if (*p == '0') zero_pad = true;
            p++;
        }
        int width = 0;
        while (*p >= '0' && *p <= '9') {
            width = width * 10 + (*p - '0');
            p++;
        }
        int prec = -1;
        if (*p == '.') {
            p++;
            prec = 0;
            while (*p >= '0' && *p <= '9') {
                prec = prec * 10 + (*p - '0');
                p++;
            }
        }
        int longs = 0;
        while (*p == 'l') {
            longs++;
            p++;
        }
        char spec = *p;
        if (spec == '%') {
            put_ch(buf, size, &pos, '%');
        } else if (spec == 's') {
            const char *s = va_arg(ap, const char *);
            if (!s) s = "(null)";
            size_t slen = 0;
            while (s[slen]) slen++;
            put_padded(buf, size, &pos, s, slen, width, false);
        } else if (spec == 'd' || spec == 'i' || spec == 'u') {
            char tmp[36];
            size_t n = 0;
            if (spec == 'u') {
                uint64_t uv = (longs >= 2) ? va_arg(ap, uint64_t)
                            : (longs == 1) ? (uint64_t)va_arg(ap, unsigned long)
                                           : (uint64_t)va_arg(ap, unsigned int);
                n = fmt_u64(tmp, uv);
            } else {
                int64_t sv = (longs >= 2) ? va_arg(ap, int64_t)
                           : (longs == 1) ? (int64_t)va_arg(ap, long)
                                          : (int64_t)va_arg(ap, int);
                uint64_t mag;
                if (sv < 0) {
                    tmp[n++] = '-';
                    mag = (uint64_t)(-(sv + 1)) + 1u;
                } else {
                    if (force_plus) tmp[n++] = '+';
                    mag = (uint64_t)sv;
                }
                n += fmt_u64(tmp + n, mag);
            }
            put_padded(buf, size, &pos, tmp, n, width, zero_pad);
        } else if (spec == 'f') {
            double dv = va_arg(ap, double);
            if (prec < 0) prec = 1;
            char tmp[48];
            size_t n = 0;
            if (dv < 0.0) {
                tmp[n++] = '-';
                dv = -dv;
            } else if (force_plus) {
                tmp[n++] = '+';
            }
            uint64_t scale = 1;
            for (int i = 0; i < prec; i++) scale *= 10;
            uint64_t scaled = (uint64_t)(dv * (double)scale + 0.5);
            uint64_t ipart = scaled / scale;
            uint64_t fpart = scaled % scale;
            n += fmt_u64(tmp + n, ipart);
            if (prec > 0) {
                tmp[n++] = '.';
                char fbuf[20];
                size_t fn = fmt_u64(fbuf, fpart);
                for (int z = (int)fn; z < prec; z++) tmp[n++] = '0';
                for (size_t i = 0; i < fn; i++) tmp[n++] = fbuf[i];
            }
            put_padded(buf, size, &pos, tmp, n, width, zero_pad);
        } else {
            put_ch(buf, size, &pos, '?');
        }
    }
    if (size > 0) {
        buf[pos < size ? pos : size - 1] = '\0';
    }
    return (int)pos;
}

int snprintf(char *buf, size_t size, const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    int r = vsnprintf(buf, size, fmt, ap);
    va_end(ap);
    return r;
}

int sprintf(char *buf, const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    int r = vsnprintf(buf, 1024, fmt, ap);
    va_end(ap);
    return r;
}

void debugf(const char *fmt, ...) {
    char line[512];
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(line, sizeof(line), fmt, ap);
    va_end(ap);
    if (n > 0) {
        size_t len = (size_t)n < sizeof(line) ? (size_t)n : sizeof(line) - 1;
        isv_write(line, len);
    }
}

void *memset(void *dst, int c, size_t n) {
    uint8_t *p = (uint8_t *)dst;
    while (n--) *p++ = (uint8_t)c;
    return dst;
}

void *memcpy(void *dst, const void *src, size_t n) {
    uint8_t *d = (uint8_t *)dst;
    const uint8_t *s = (const uint8_t *)src;
    while (n--) *d++ = *s++;
    return dst;
}

/* GCC nested-function trampoline cache-flush hook (for bench_rsp) */
void _flush_cache(void *addr, int nbytes, int cache) {
    (void)addr; (void)nbytes; (void)cache;
}

/* Freestanding 64-bit integer division/modulo (avoids Debian mips32r2 PIC libgcc.a) */
static uint64_t udivmoddi4(uint64_t num, uint64_t den, uint64_t *rem_out) {
    uint64_t q = 0, r = 0;
    if (den == 0) {
        if (rem_out) *rem_out = 0;
        return 0;
    }
    for (int i = 63; i >= 0; i--) {
        r = (r << 1) | ((num >> i) & 1ULL);
        if (r >= den) {
            r -= den;
            q |= (1ULL << i);
        }
    }
    if (rem_out) *rem_out = r;
    return q;
}

uint64_t __udivdi3(uint64_t a, uint64_t b) { return udivmoddi4(a, b, 0); }
uint64_t __umoddi3(uint64_t a, uint64_t b) { uint64_t r = 0; udivmoddi4(a, b, &r); return r; }
int64_t __divdi3(int64_t a, int64_t b) {
    bool neg = (a < 0) ^ (b < 0);
    uint64_t ua = a < 0 ? (uint64_t)(-(a + 1)) + 1ULL : (uint64_t)a;
    uint64_t ub = b < 0 ? (uint64_t)(-(b + 1)) + 1ULL : (uint64_t)b;
    uint64_t q = udivmoddi4(ua, ub, 0);
    return neg ? -(int64_t)q : (int64_t)q;
}
int64_t __moddi3(int64_t a, int64_t b) {
    bool neg = (a < 0);
    uint64_t ua = a < 0 ? (uint64_t)(-(a + 1)) + 1ULL : (uint64_t)a;
    uint64_t ub = b < 0 ? (uint64_t)(-(b + 1)) + 1ULL : (uint64_t)b;
    uint64_t r = 0;
    udivmoddi4(ua, ub, &r);
    return neg ? -(int64_t)r : (int64_t)r;
}

/* Freestanding 64-bit int <-> hard-float helpers for -mabi=32 -mfp32 */
double __floatundidf(uint64_t v) {
    uint32_t hi = (uint32_t)(v >> 32);
    uint32_t lo = (uint32_t)v;
    return (double)hi * 4294967296.0 + (double)lo;
}
double __floatdidf(int64_t v) {
    if (v < 0) {
        uint64_t mag = (uint64_t)(-(v + 1)) + 1ULL;
        return -__floatundidf(mag);
    }
    return __floatundidf((uint64_t)v);
}
float __floatdisf(int64_t v) { return (float)__floatdidf(v); }
float __floatundisf(uint64_t v) { return (float)__floatundidf(v); }
uint64_t __fixunsdfdi(double d) {
    if (d <= 0.0) return 0ULL;
    double hi_d = d / 4294967296.0;
    uint32_t hi = (uint32_t)hi_d;
    double rem = d - (double)hi * 4294967296.0;
    uint32_t lo = (rem > 0.0) ? (uint32_t)rem : 0u;
    return ((uint64_t)hi << 32) | (uint64_t)lo;
}
int64_t __fixdfdi(double d) {
    if (d < 0.0) return -(int64_t)__fixunsdfdi(-d);
    return (int64_t)__fixunsdfdi(d);
}

void sysbench_finish(void) {
    SYSB_SENTINEL[0] = 0x53595342u; /* "SYSB" */
    SYSB_SENTINEL[1] = 0x00000001u; /* done */
    /* EMUX XIOCTL_EXIT (0x4200_006C) -> clean exit on nemu64_runner */
    asm volatile(".word 0x4200006C");
    /* Self-halt loop -> clean halt=self_loop on rom_runner */
    asm volatile("1: j 1b; nop");
}
"""

RSP_SLICE_MAIN_C = r"""
#include <stdint.h>
#include <stdbool.h>
#include <libdragon.h>

DEFINE_RSP_UCODE(rsp_bench);

#define SP_DMEM ((volatile uint32_t *)0xA4000000u)
#define SP_STATUS (*(volatile uint32_t *)0xA4040010u)

static volatile uint32_t g_rsp_t1 = 0;
static volatile bool g_rsp_finish = false;

static void sp_done(void) {
    g_rsp_t1 = TICKS_READ();
    g_rsp_finish = true;
}

int main(void) {
    rsp_init();
    debug_init_isviewer();
    debug_init_usblog();
    debugf("n64-systembench [slice:rsp] v2 is alive\n");

    disable_interrupts();
    register_SP_handler(sp_done);
    rsp_load(&rsp_bench);

    uint32_t t0 = TICKS_READ();
    rsp_run_async();
    while (!g_rsp_finish) {}

    unregister_SP_handler(sp_done);
    uint32_t status = SP_STATUS;
    uint32_t dp0 = SP_DMEM[0];
    uint32_t dp1 = SP_DMEM[1];
    debugf("*** RSP bench_rsp [2097152]\n");
    debugf("RSP loop:    %7ld COP0 cycles\n", (long)TICKS_DISTANCE(t0, g_rsp_t1));
    debugf("DP_CLOCK:    %7ld -> %7ld (delta %ld)\n", (long)dp0, (long)dp1, (long)((dp1 - dp0) & 0xFFFFFFu));
    debugf("SP_STATUS: %u\n", (unsigned)status);
    debugf("Benchmarks done\n");
    sysbench_finish();
    return 0;
}
"""

SLICE_FILTERS: dict[str, list[str]] = {
    "sysbench_rdram": ["bench_ram_"],
    "sysbench_rcp_io": ["bench_rcp_io_"],
    "sysbench_pi": ["bench_pidma", "bench_piior", "bench_piiow"],
    "sysbench_si_joybus": ["bench_sidmaw_", "bench_siior", "bench_siiow", "bench_joybus_"],
}


def run(cmd: list[str], cwd: Path | None = None) -> None:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"Command failed ({proc.returncode}): {' '.join(cmd)}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )


def build_ipl3(work: Path) -> bytes:
    asm_path = work / "ipl3.S"
    obj_path = work / "ipl3.o"
    elf_path = work / "ipl3.elf"
    bin_path = work / "ipl3.bin"
    asm_path.write_text(IPL3_ASM, encoding="utf-8")
    run(["mips-linux-gnu-as", "-march=vr4300", "-mabi=32", "-EB", "-G", "0", str(asm_path), "-o", str(obj_path)])
    run(["mips-linux-gnu-ld", "-EB", "-Ttext=0xA4000040", "-e", "_ipl3_start", str(obj_path), "-o", str(elf_path)])
    run(["mips-linux-gnu-objcopy", "-j", ".text", "-O", "binary", str(elf_path), str(bin_path)])
    raw = bin_path.read_bytes()
    if len(raw) > 4032:
        raise RuntimeError(f"IPL3 too large: {len(raw)} bytes")
    return raw.ljust(4032, b"\x00")


def make_filtered_main_c(orig_src: str, prefixes: list[str], slice_name: str) -> str:
    """Keep only matching entries in `benchmark_t benchs[] = { ... };`."""
    m = re.search(r"(benchmark_t\s+benchs\[\]\s*=\s*\{)([\s\S]*?)(\n\s*\};)", orig_src)
    if not m:
        raise RuntimeError("Could not locate `benchmark_t benchs[]` in main.c")
    body_lines = m.group(2).splitlines()
    kept = []
    for line in body_lines:
        stripped = line.strip()
        if stripped.startswith("{") and any(p in stripped for p in prefixes):
            kept.append(line)
    if not kept:
        raise RuntimeError(f"Slice {slice_name} matched 0 benchmarks")
    patched = (
        orig_src[: m.start(2)]
        + "\n"
        + "\n".join(kept)
        + orig_src[m.end(2) :]
    )
    patched = patched.replace(
        'debugf("n64-systembench is alive\\n");',
        f'debugf("n64-systembench [slice:{slice_name}] is alive\\n");',
    )
    return patched


def compile_rom(
    work: Path,
    ipl3_bytes: bytes,
    main_c_path: Path,
    out_rom: Path,
    title: str,
    libgcc: str,
) -> dict:
    cflags = [
        "-march=vr4300",
        "-mtune=vr4300",
        "-mabi=n32",
        "-EB",
        "-G", "0",
        "-mno-abicalls",
        "-fno-pic",
        "-mhard-float",
        "-fno-builtin",
        "-ffreestanding",
        "-O2",
        "-Wall",
        "-Wno-unused-function",
        "-Wno-unused-variable",
        "-Wno-format",
        "-I", str(work / "include"),
    ]
    main_o = work / f"{out_rom.stem}_main.o"
    elf_path = work / f"{out_rom.stem}.elf"
    bin_path = work / f"{out_rom.stem}.bin"

    run(["mips-linux-gnu-gcc", *cflags, "-c", str(main_c_path), "-o", str(main_o)])
    run([
        "mips-linux-gnu-ld",
        "-m", "elf32btsmipn32",
        "-EB",
        "-T", str(work / "n64.ld"),
        str(work / "crt0.o"),
        str(main_o),
        str(work / "shim.o"),
        "-o", str(elf_path),
    ])
    run(["mips-linux-gnu-objcopy", "-O", "binary", str(elf_path), str(bin_path)])

    payload = bin_path.read_bytes()
    # Minimum N64 ROM size is 1 MiB + 4 KiB (0x101000) so PI DMA of 1 MiB never overreads
    rom_size = max(0x101000, ((0x1000 + len(payload) + 0xFFF) // 0x1000) * 0x1000)
    rom = bytearray(rom_size)
    rom[0x40 : 0x40 + 4032] = ipl3_bytes
    rom[0x1000 : 0x1000 + len(payload)] = payload
    patch_n64_header(rom, title=title, boot_pc=0x80001000)
    out_rom.parent.mkdir(parents=True, exist_ok=True)
    out_rom.write_bytes(rom)
    return {
        "rom": str(out_rom),
        "size_bytes": len(rom),
        "payload_bytes": len(payload),
        "entry_point": "0x80001000",
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", type=Path, default=Path("refs/repos/n64-systembench"))
    ap.add_argument("--out", type=Path, default=Path("tests/external_suites/roms/n64-systembench"))
    args = ap.parse_args()

    orig_main_c = (args.src / "src" / "main.c").read_text(encoding="utf-8")
    libgcc = subprocess.check_output(
        ["mips-linux-gnu-gcc", "-march=vr4300", "-mabi=32", "-EB", "-msoft-float", "-print-libgcc-file-name"],
        text=True,
    ).strip()

    with tempfile.TemporaryDirectory(prefix="build_sysbench_") as td:
        work = Path(td)
        (work / "include").mkdir()
        (work / "libdragon" / "include").mkdir(parents=True)
        (work / "src").mkdir()

        (work / "include" / "libdragon.h").write_text(LIBDRAGON_H, encoding="utf-8")
        (work / "include" / "stdio.h").write_text(STDIO_H, encoding="utf-8")
        (work / "include" / "stdalign.h").write_text(STDALIGN_H, encoding="utf-8")
        (work / "libdragon" / "include" / "regsinternal.h").write_text(REGSINTERNAL_H, encoding="utf-8")
        (work / "n64.ld").write_text(LINKER_LD, encoding="utf-8")
        (work / "crt0.S").write_text(CRT0_ASM, encoding="utf-8")
        (work / "shim.c").write_text(SHIM_C, encoding="utf-8")

        ipl3_bytes = build_ipl3(work)
        run([
            "mips-linux-gnu-as", "-march=vr4300", "-mabi=n32", "-EB", "-G", "0",
            str(work / "crt0.S"), "-o", str(work / "crt0.o"),
        ])
        run([
            "mips-linux-gnu-gcc",
            "-march=vr4300", "-mtune=vr4300", "-mabi=n32", "-EB", "-G", "0",
            "-mno-abicalls", "-fno-pic", "-mhard-float", "-fno-builtin",
            "-ffreestanding", "-O2", "-I", str(work / "include"),
            "-c", str(work / "shim.c"), "-o", str(work / "shim.o"),
        ])

        built = []

        # 1. Full unmodified upstream n64-systembench.z64
        full_src = work / "src" / "main.c"
        full_src.write_text(orig_main_c, encoding="utf-8")
        built.append(
            compile_rom(work, ipl3_bytes, full_src, args.out / "n64-systembench.z64", "n64-systembench", libgcc)
        )

        # 2. Subsystem-isolated slices from main.c
        for slice_name, prefixes in SLICE_FILTERS.items():
            s_path = work / "src" / f"{slice_name}.c"
            s_path.write_text(make_filtered_main_c(orig_main_c, prefixes, slice_name), encoding="utf-8")
            built.append(
                compile_rom(work, ipl3_bytes, s_path, args.out / f"{slice_name}.z64", slice_name, libgcc)
            )

        # 3. Standalone RSP benchmark slice (src/rsp_bench.S)
        rsp_path = work / "src" / "sysbench_rsp.c"
        rsp_path.write_text(RSP_SLICE_MAIN_C, encoding="utf-8")
        built.append(
            compile_rom(work, ipl3_bytes, rsp_path, args.out / "sysbench_rsp.z64", "sysbench_rsp", libgcc)
        )

        for info in built:
            print(f"[BUILT] {info['rom']} (rom={info['size_bytes']}B payload={info['payload_bytes']}B)")


if __name__ == "__main__":
    main()
