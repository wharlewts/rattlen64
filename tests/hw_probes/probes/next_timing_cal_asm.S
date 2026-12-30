/*
 * Handwritten VR4300i MIPS assembly kernel for `next_timing_cal`
 * (Case IDs 4999, 4900..4908 — 85 records total).
 *
 * Physical-N64-safe cycle-accurate timing calibration & timing-candidate
 * discriminator (`main` vs `overlap` vs `wait` vs `lane`).
 *
 * Safety & Determinism Invariants:
 *   - Interrupts disabled (`Status = 0x3400_0000`, IE=0, EXL=0, ERL=0).
 *   - All loops strictly bounded; zero RDP commands; zero unsafe PIF ctrl bytes.
 *   - Every timed routine performs an I-cache warm-up pass before measurement.
 *   - Runs BEFORE `n64p_init` / `vi_screen_init` with pinned `.text.probe_asm`,
 *     `.text.probe_main`, and `.bss` -> 0 observer drift (normal vs silent).
 *   - Restores all modified COP0 / PI / SP / VI / SI / FCSR state before return.
 *
 * Memory Scratch Map (all within base 4 MiB RDRAM):
 *   0xA010_0000  Bank 1 uncached (VI_ORIGIN during 4901.7..8 only)
 *   0xA020_0000  Bank 2 Row 0 uncached RDRAM
 *   0xA020_0800  Bank 2 Row 1 uncached RDRAM (+2 KiB)
 *   0xA030_0000  Bank 3 Row 0 uncached RDRAM
 *   0x8022_0000  Bank 2 cached D-cache scratch (64 lines = 1 KiB)
 *   0x8022_2000  Bank 2 cached D-cache 8 KiB conflict alias
 *   0x8024_0000  Bank 2 64-line (2 KiB) I-cache refill sled
 *   0x8025_0000  Bank 2 dynamic code stubs (4908.3, 4908.6, 4908.7)
 *   0x0026_0000  Uncached SI/PI/SP DMA scratch (0xA026_0000..0xA026_3FFF)
 *   0xA03F_D000  Uncached COP2 lane probe buffer
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_timing_cal
    .globl probe_timing_cal_end

/* Helper macro: emit 32-bit word into out[] cursor ($s7) */
    .macro EMIT r
    sw    \r, 0($s7)
    addiu $s7, $s7, 4
    .endm

/* Helper macro: warm up routine `fn` (2 iters), then measure `n` iters -> EMIT $v0 */
    .macro MEASURE fn, n
    jal   \fn
    ori   $a0, $zero, 2
    jal   \fn
    ori   $a0, $zero, \n
    EMIT  $v0
    .endm

/* Helper macro: clear all MI masks and SP IRQ */
    .macro CLEAR_MI_SP
    lui   $t0, 0xA430
    ori   $t1, $zero, 0x0555
    sw    $t1, 0x000C($t0)          /* MI_INTR_MASK: clear all 6 masks */
    lui   $t0, 0xA404
    ori   $t1, $zero, 0x000A        /* SP_STATUS: SET_HALT | CLR_INTR */
    sw    $t1, 0x0010($t0)
    .endm

/* =========================================================================
 * Entry: void probe_timing_cal(uint32_t out[85])
 * ========================================================================= */
probe_timing_cal:
    addiu $sp, $sp, -64
    sw    $s0,  0($sp)
    sw    $s1,  4($sp)
    sw    $s2,  8($sp)
    sw    $s3, 12($sp)
    sw    $s4, 16($sp)
    sw    $s5, 20($sp)
    sw    $s6, 24($sp)
    sw    $s7, 28($sp)
    sw    $ra, 32($sp)

    /* Save COP0 Status, Compare, FCSR */
    mfc0  $t0, $12
    mfc0  $t1, $11
    cfc1  $t2, $31
    sw    $t0, 36($sp)
    sw    $t1, 40($sp)
    sw    $t2, 44($sp)

    /* Deterministic CPU/FPU/RCP baseline: IE=0, CU0=1, CU1=1, FR=1, CU2=0 */
    lui   $t0, 0x3400
    mtc0  $t0, $12
    lui   $t0, 0x0100
    ctc1  $t0, $31                  /* FCSR: FS=1, RN, enables=0 */
    nop
    nop
    nop

    /* Ensure VI is OFF, MI masks cleared, SP halted & IRQ clear */
    lui   $t0, 0xA440
    sw    $zero, 0x0000($t0)        /* VI_STATUS = 0 */
    sw    $zero, 0x0010($t0)        /* VI_CURRENT = 0 (clear VI IRQ) */
    CLEAR_MI_SP

    /* Output cursor $s7 = out */
    move  $s7, $a0

    /* ---------------------------------------------------------------------
     * Case 4999 (1 record): Preflight magic "TC01" (0x54433031)
     * --------------------------------------------------------------------- */
    lui   $t0, 0x5443
    ori   $t0, $t0, 0x3031
    EMIT  $t0

    /* ---------------------------------------------------------------------
     * Case 4900 (12 records): Timing-Candidate Discriminator I
     *   Posted-write drain (`overlap` vs `wait`) & SysAD write buffer saturation
     * --------------------------------------------------------------------- */
    lui   $s0, 0xA404               /* SP regs */
    lui   $s1, 0xA430               /* MI regs */
    lui   $s2, 0xA020               /* Bank 2 uncached RDRAM */
    ori   $s3, $zero, 8             /* SP_STATUS CLR_INTR */
    ori   $s4, $zero, 1             /* MI_INTR_MASK CLR_SP */
    lui   $s5, 0x1234
    ori   $s5, $s5, 0x5678          /* store data pattern */

    /* 4900.0..3: 64x SP_STATUS posted write x immediate LW SP_STATUS 2x2 contrast */
    MEASURE .Lk_4900_0, 64          /* 4900.0: C(NOP, NOP) */
    MEASURE .Lk_4900_1, 64          /* 4900.1: C(SW_SP, NOP) */
    MEASURE .Lk_4900_2, 64          /* 4900.2: C(NOP, LW_SP) */
    MEASURE .Lk_4900_3, 64          /* 4900.3: C(SW_SP, LW_SP) gap=0 */

    /* 4900.4..6: 64x MI_INTR_MASK posted write x immediate LW MI_INTR contrast */
    MEASURE .Lk_4900_4, 64          /* 4900.4: C(SW_MI, NOP) */
    MEASURE .Lk_4900_5, 64          /* 4900.5: C(NOP, LW_MI) */
    MEASURE .Lk_4900_6, 64          /* 4900.6: C(SW_MI, LW_MI) gap=0 */

    /* 4900.7: 64x SP_STATUS posted write + gap=8 NOPs + LW SP_STATUS */
    MEASURE .Lk_4900_7, 64          /* 4900.7: C(SW_SP, gap=8, LW_SP) */

    /* 4900.8..9: SysAD 4-entry write buffer slack (4 SW) vs saturation (8 SW) */
    MEASURE .Lk_4900_8, 64          /* 4900.8: 64x (4 uncached SW + 32 NOPs) */
    MEASURE .Lk_4900_9, 64          /* 4900.9: 64x (8 back-to-back uncached SW) */

    /* 4900.10: 64x (8 back-to-back failed SC, ll_bit=0) */
    /* Clear ll_bit cleanly via one dummy failed SC (ll_bit is 0 from boot) */
    ori   $t0, $zero, 1
    sc    $t0, 0($s2)               /* if ll_bit was somehow 1, now 0 */
    MEASURE .Lk_4900_10, 64         /* 4900.10: 64x (8 failed SC to uncached RDRAM) */

    /* 4900.11: 64x (5 back-to-back posted SW SP_STATUS=8 + 32 NOPs) FIFO overflow */
    MEASURE .Lk_4900_11, 64         /* 4900.11: 5-write FIFO overflow stall */

    /* Drain any lingering posted writes */
    .rept 32
    nop
    .endr

    /* ---------------------------------------------------------------------
     * Case 4901 (10 records): Timing-Candidate Discriminator II
     *   Lane-specific (even/odd/64-bit/LW-$zero) & RDRAM open-row/bank/VI/refresh
     * --------------------------------------------------------------------- */
    lui   $s2, 0xA020               /* Bank 2 Row 0 */
    lui   $s3, 0xA030               /* Bank 3 Row 0 */
    lui   $s4, 0xA010               /* Bank 1 Row 0 (same bank as VI_ORIGIN) */
    sw    $zero, 0($s2)
    sw    $zero, 4($s2)
    sw    $zero, 0x0800($s2)
    sw    $zero, 0($s3)
    sw    $zero, 0($s4)

    /* 4901.0: 64x uncached LW even word lane (+0, phys&4==0) */
    MEASURE .Lk_4901_0, 64
    /* 4901.1: 64x uncached LW odd word lane (+4, phys&4==4) */
    MEASURE .Lk_4901_1, 64
    /* 4901.2: 64x uncached LD 64-bit dual-lane (0xA020_0000) */
    MEASURE .Lk_4901_2, 64
    /* 4901.3: 64x uncached LW $zero (same row, VI OFF) */
    MEASURE .Lk_4901_3, 64
    /* 4901.4: 64x uncached LW $t1 (same row HIT, VI OFF) */
    MEASURE .Lk_4901_4, 64
    /* 4901.5: 64x uncached LW alternating Row 0 <-> Row 1 in Bank 2 (row MISS, VI OFF) */
    MEASURE .Lk_4901_5, 32
    /* 4901.6: 64x uncached LW alternating Bank 2 <-> Bank 3 (cross-bank HIT, VI OFF) */
    MEASURE .Lk_4901_6, 32

    /* Temporarily enable NTSC VI scanout (VI_ORIGIN = 0x0010_0000, Bank 1) */
    lui   $t0, 0xA440
    lui   $t1, 0x0010
    sw    $t1, 0x0004($t0)          /* VI_ORIGIN = 0x0010_0000 */
    ori   $t1, $zero, 320
    sw    $t1, 0x0008($t0)          /* VI_WIDTH = 320 */
    ori   $t1, $zero, 0x020D
    sw    $t1, 0x0018($t0)          /* VI_V_SYNC = 525 */
    ori   $t1, $zero, 0x0C15
    sw    $t1, 0x001C($t0)          /* VI_H_SYNC = 0x0C15 */
    lui   $t1, 0x006C
    ori   $t1, $t1, 0x02EC
    sw    $t1, 0x0024($t0)          /* VI_H_VIDEO */
    lui   $t1, 0x0025
    ori   $t1, $t1, 0x01FF
    sw    $t1, 0x0028($t0)          /* VI_V_VIDEO */
    ori   $t1, $zero, 0x0200
    sw    $t1, 0x0030($t0)          /* VI_X_SCALE */
    ori   $t1, $zero, 0x0400
    sw    $t1, 0x0034($t0)          /* VI_Y_SCALE */
    ori   $t1, $zero, 0x320E
    sw    $t1, 0x0000($t0)          /* VI_STATUS: 16bpp active */
    nop
    nop

    /* 4901.7: 64x uncached LW Bank 1 (same bank as VI_ORIGIN, VI ON) */
    move  $s5, $s4
    MEASURE .Lk_4901_vi, 64
    /* 4901.8: 64x uncached LW Bank 2 (different bank from VI_ORIGIN, VI ON) */
    move  $s5, $s2
    MEASURE .Lk_4901_vi, 64

    /* Disable VI immediately and clear VI IRQ */
    lui   $t0, 0xA440
    sw    $zero, 0x0000($t0)
    sw    $zero, 0x0010($t0)
    .rept 32
    nop
    .endr

    /* 4901.9: 128x uncached LW same row (VI OFF — refresh span) */
    MEASURE .Lk_4901_4, 128

    /* ---------------------------------------------------------------------
     * Case 4902 (10 records): Cache Miss Refill, Dirty Writeback, CACHE ops & I-Cache
     * --------------------------------------------------------------------- */
    lui   $s0, 0x8022               /* cached scratch base */
    lui   $s1, 0x8022
    ori   $s1, $s1, 0x2000          /* +8 KiB D-cache alias */

    /* 4902.0: 128x D-cache HIT LW */
    MEASURE .Lk_4902_0, 128
    /* 4902.1: 128x D-cache HIT SW */
    MEASURE .Lk_4902_1, 128

    /* 4902.2: 64x D-cache CLEAN MISS sequential 16B stride (warm I-cache, cold D-cache) */
    jal   .Lk_4902_2
    ori   $a0, $zero, 2             /* warm I-cache */
    jal   .L_inval_d_64             /* invalidate all 64 D-lines at 0x8022_0000 */
    nop
    jal   .Lk_4902_2
    ori   $a0, $zero, 64
    EMIT  $v0

    /* 4902.3: 64x D-cache CLEAN MISS 8 KiB alias conflict (32 iters x 2 loads) */
    jal   .Lk_4902_3
    ori   $a0, $zero, 2             /* warm I-cache */
    cache 0x01, 0($s0)              /* Index_Writeback_Invalidate_D */
    sync
    jal   .Lk_4902_3
    ori   $a0, $zero, 32
    EMIT  $v0

    /* 4902.4: 64x D-cache DIRTY MISS + WRITEBACK 8 KiB alias conflict (32 iters x 2 stores) */
    jal   .Lk_4902_4
    ori   $a0, $zero, 2             /* warm I-cache; leaves line dirty at $s1 */
    /* Line at $s1 is now valid+dirty -> first SW to $s0 evicts dirty $s1, etc. */
    jal   .Lk_4902_4
    ori   $a0, $zero, 32
    EMIT  $v0
    cache 0x01, 0($s0)              /* clean up dirty alias line */

    /* 4902.5: 64x Hit_Writeback_Invalidate_D (0x15) on CLEAN resident lines */
    jal   .Lk_4902_5
    ori   $a0, $zero, 2             /* warm I-cache */
    jal   .L_inval_d_64
    nop
    /* Pre-load 64 lines CLEAN */
    move  $t0, $s0
    ori   $t1, $zero, 64
.L_clean_load_64:
    lw    $t2, 0($t0)
    addiu $t0, $t0, 16
    addiu $t1, $t1, -1
    bne   $t1, $zero, .L_clean_load_64
    nop
    jal   .Lk_4902_5
    ori   $a0, $zero, 64
    EMIT  $v0

    /* 4902.6: 64x Hit_Writeback_Invalidate_D (0x15) on DIRTY resident lines */
    /* Pre-dirty 64 lines */
    move  $t0, $s0
    ori   $t1, $zero, 64
.L_dirty_store_64:
    sw    $t1, 0($t0)
    addiu $t0, $t0, 16
    addiu $t1, $t1, -1
    bne   $t1, $zero, .L_dirty_store_64
    nop
    jal   .Lk_4902_5
    ori   $a0, $zero, 64
    EMIT  $v0

    /* 4902.7: 64x Create_Dirty_Exclusive_D (0x0D) on invalid lines */
    jal   .Lk_4902_7
    ori   $a0, $zero, 2             /* warm I-cache */
    jal   .L_inval_d_64
    nop
    jal   .Lk_4902_7
    ori   $a0, $zero, 64
    EMIT  $v0
    jal   .L_inval_d_64             /* writeback & clean up dirty lines */
    nop

    /* 4902.8..9: I-cache 64-line (2048 B = 512 insns) COLD vs WARM sled at 0x8024_0000 */
    lui   $s2, 0x8024
    move  $t0, $s2
    ori   $t1, $zero, 510
.L_build_sled:
    sw    $zero, 0($t0)             /* NOP */
    addiu $t0, $t0, 4
    addiu $t1, $t1, -1
    bne   $t1, $zero, .L_build_sled
    nop
    lui   $t2, 0x03E0
    ori   $t2, $t2, 0x0008          /* jr $ra */
    sw    $t2, 0($t0)
    sw    $zero, 4($t0)             /* nop */

    /* Flush all 128 D-lines (2048 B) of sled to RDRAM */
    move  $t0, $s2
    ori   $t1, $zero, 128
.L_flush_sled_d:
    cache 0x19, 0($t0)              /* Hit_Writeback_D */
    addiu $t0, $t0, 16
    addiu $t1, $t1, -1
    bne   $t1, $zero, .L_flush_sled_d
    nop
    sync

    /* Warm caller wrapper .Lk_4902_icache first */
    jal   .Lk_4902_icache
    nop
    /* Now invalidate ALL 64 I-cache lines of sled (0x8024_0000..0x8024_07E0) */
    move  $t0, $s2
    ori   $t1, $zero, 64
.L_inval_sled_i:
    cache 0x10, 0($t0)              /* Hit_Invalidate_I */
    addiu $t0, $t0, 32
    addiu $t1, $t1, -1
    bne   $t1, $zero, .L_inval_sled_i
    nop
    sync

    /* 4902.8: COLD execution of 64-line sled (64 I-cache fills) */
    jal   .Lk_4902_icache
    nop
    EMIT  $v0

    /* 4902.9: WARM execution of exact same 64-line sled (0 I-cache fills) */
    jal   .Lk_4902_icache
    nop
    EMIT  $v0

    /* ---------------------------------------------------------------------
     * Case 4903 (10 records): VR4300i Integer Pipeline & Interlocks
     * --------------------------------------------------------------------- */
    lui   $s0, 0x8022
    sw    $zero, 0($s0)             /* hot D-cache line */
    lui   $s1, 0x1234
    ori   $s1, $s1, 0x5678          /* dividend / mul operand A */
    ori   $s2, $zero, 0x1234        /* divisor / mul operand B */
    lui   $s3, 0x0012
    ori   $s3, $s3, 0x3456
    dsll32 $s3, $s3, 0
    or    $s3, $s3, $s1             /* 64-bit operand A */
    lui   $s4, 0x0000
    ori   $s4, $s4, 0x5678          /* 64-bit operand B */
    lui   $s5, 0x7FFF
    ori   $s5, $s5, 0xFFFF          /* safe Compare value */

    MEASURE .Lk_4903_0, 64          /* 4903.0: 4-ALU baseline */
    MEASURE .Lk_4903_1, 64          /* 4903.1: Load-use hazard */
    MEASURE .Lk_4903_2, 64          /* 4903.2: Load non-dependent control */
    MEASURE .Lk_4903_3, 64          /* 4903.3: MULT + MFLO */
    MEASURE .Lk_4903_4, 64          /* 4903.4: DMULT + MFLO */
    MEASURE .Lk_4903_5, 64          /* 4903.5: DIV + MFLO */
    MEASURE .Lk_4903_6, 64          /* 4903.6: DDIV + MFLO */
    MEASURE .Lk_4903_7, 64          /* 4903.7: MULT + 4 independent ALU + MFLO */
    MEASURE .Lk_4903_8, 64          /* 4903.8: Untaken BEQL (branch-likely nullify) */
    MEASURE .Lk_4903_9, 64          /* 4903.9: MTC0 Compare stall */

    /* ---------------------------------------------------------------------
     * Case 4904 (10 records): VR4300i COP1 FPU Pipeline & Interlocks
     * --------------------------------------------------------------------- */
    lui   $t0, 0x0100
    ctc1  $t0, $31                  /* FCSR = FS=1, RN, enables=0 */
    mtc1  $zero, $f0                /* $f0 = 0.0f */
    lui   $t0, 0x3FC0
    mtc1  $t0, $f2                  /* $f2 = 1.5f (non-pow2) */
    lui   $t0, 0x3FA0
    mtc1  $t0, $f4                  /* $f4 = 1.25f (non-pow2) */
    lui   $t0, 0x4000
    mtc1  $t0, $f8                  /* $f8 = 2.0f (exact power of 2!) */
    lui   $t0, 0x3FF8
    dsll32 $t0, $t0, 0
    dmtc1 $t0, $f12                 /* $f12 = 1.5d (non-pow2) */
    lui   $t0, 0x3FF4
    dsll32 $t0, $t0, 0
    dmtc1 $t0, $f14                 /* $f14 = 1.25d (non-pow2) */
    nop

    MEASURE .Lk_4904_0, 64          /* 4904.0: ADD.S (normal) */
    MEASURE .Lk_4904_1, 64          /* 4904.1: MUL.S (normal 1.5*1.25) */
    MEASURE .Lk_4904_2, 64          /* 4904.2: MUL.S (pow2 1.5*2.0 early exit) */
    MEASURE .Lk_4904_3, 64          /* 4904.3: MUL.D (normal 1.5*1.25) */
    MEASURE .Lk_4904_4, 64          /* 4904.4: DIV.S (normal 1.5/1.25) */
    MEASURE .Lk_4904_5, 64          /* 4904.5: SQRT.S (normal sqrt(1.5)) */
    MEASURE .Lk_4904_6, 64          /* 4904.6: DIV.D (normal 1.5/1.25) */
    MEASURE .Lk_4904_7, 64          /* 4904.7: SQRT.D (normal sqrt(1.5)) */
    MEASURE .Lk_4904_8, 64          /* 4904.8: DIV.S (zero 0.0/1.25 early exit) */
    MEASURE .Lk_4904_9, 32          /* 4904.9: Dependent ADD.S -> ADD.S chain (64 ops) */

    /* ---------------------------------------------------------------------
     * Case 4905 (8 records): Bus & MMIO Read/Write Latencies
     * --------------------------------------------------------------------- */
    lui   $s0, 0xB001               /* Cart ROM sentinel 0xB001_0000 */
    lui   $s1, 0xA400
    ori   $s1, $s1, 0x0800          /* SP DMEM +0x800 */
    lui   $s2, 0xA400
    ori   $s2, $s2, 0x1800          /* SP IMEM +0x800 */
    lui   $s3, 0xA430
    ori   $s3, $s3, 0x0004          /* MI_VERSION */
    lui   $s4, 0xA440
    ori   $s4, $s4, 0x0010          /* VI_CURRENT */

    /* Ensure PI idle before cart ROM reads */
    jal   .L_pi_wait
    nop

    /* 4905.0: 64x Cart ROM LW (default PI_BSD_DOM1) */
    move  $s5, $s0
    MEASURE .Lk_4905_lw, 64

    /* 4905.1: 64x Cart ROM LW with slower safe PI_BSD_DOM1 (LAT=0x80, PWD=0x24, RLS=0x03) */
    lui   $t0, 0xA460
    lw    $t4, 0x0014($t0)          /* save DOM1_LAT */
    lw    $t5, 0x0018($t0)          /* save DOM1_PWD */
    lw    $t6, 0x0020($t0)          /* save DOM1_RLS */
    ori   $t1, $zero, 0x0080
    sw    $t1, 0x0014($t0)
    ori   $t1, $zero, 0x0024
    sw    $t1, 0x0018($t0)
    ori   $t1, $zero, 0x0003
    sw    $t1, 0x0020($t0)
    move  $s5, $s0
    MEASURE .Lk_4905_lw, 64
    /* Restore PI_BSD_DOM1 */
    lui   $t0, 0xA460
    sw    $t4, 0x0014($t0)
    sw    $t5, 0x0018($t0)
    sw    $t6, 0x0020($t0)

    /* 4905.2..3: 64x SP DMEM LW & SW */
    move  $s5, $s1
    MEASURE .Lk_4905_lw, 64
    MEASURE .Lk_4905_sw, 64

    /* 4905.4..5: 64x SP IMEM LW & SW */
    move  $s5, $s2
    MEASURE .Lk_4905_lw, 64
    MEASURE .Lk_4905_sw, 64

    /* 4905.6: 64x MI_VERSION LW (local MI bank 3) */
    move  $s5, $s3
    MEASURE .Lk_4905_lw, 64

    /* 4905.7: 64x VI_CURRENT LW (RCP C-Bus bank 4) */
    move  $s5, $s4
    MEASURE .Lk_4905_lw, 64

    /* ---------------------------------------------------------------------
     * Case 4906 (8 records): DMA Engine Latencies (PI, SP, SI)
     * --------------------------------------------------------------------- */
    /* 4906.0: PI DMA Cart->RDRAM 64B (warm up once, then measure) */
    ori   $a1, $zero, 63
    jal   .Lk_pi_dma
    nop
    ori   $a1, $zero, 63
    jal   .Lk_pi_dma
    nop
    EMIT  $v0

    /* 4906.1: PI DMA Cart->RDRAM 1024B */
    ori   $a1, $zero, 1023
    jal   .Lk_pi_dma
    nop
    EMIT  $v0

    /* 4906.2: PI DMA Cart->RDRAM 4096B */
    ori   $a1, $zero, 4095
    jal   .Lk_pi_dma
    nop
    EMIT  $v0

    /* 4906.3: 16x SP DMA RDRAM->DMEM 64B */
    ori   $a1, $zero, 63
    jal   .Lk_sp_dma_rd
    ori   $a0, $zero, 2             /* warm up */
    ori   $a1, $zero, 63
    jal   .Lk_sp_dma_rd
    ori   $a0, $zero, 16
    EMIT  $v0

    /* 4906.4: 16x SP DMA RDRAM->DMEM 1024B */
    ori   $a1, $zero, 1023
    jal   .Lk_sp_dma_rd
    ori   $a0, $zero, 16
    EMIT  $v0

    /* 4906.5: 16x SP DMA DMEM->RDRAM 1024B */
    ori   $a1, $zero, 1023
    jal   .Lk_sp_dma_wr
    ori   $a0, $zero, 2             /* warm up */
    ori   $a1, $zero, 1023
    jal   .Lk_sp_dma_wr
    ori   $a0, $zero, 16
    EMIT  $v0

    /* Prepare safe 64B SI buffer at 0xA026_0000 (all zero, ctrl=0x00) */
    lui   $t0, 0xA026
    ori   $t1, $zero, 16
.L_zero_si_buf:
    sw    $zero, 0($t0)
    addiu $t0, $t0, 4
    addiu $t1, $t1, -1
    bne   $t1, $zero, .L_zero_si_buf
    nop

    /* 4906.6: SI DMA WR64B (ctrl=0x00, no Joybus) — warm up then measure */
    jal   .Lk_si_wr64b
    nop
    jal   .Lk_si_wr64b
    nop
    EMIT  $v0

    /* 4906.7: SI DMA RD64B (after WR64B [0xFE, 0.., ctrl=0x01], empty Joybus list) */
    lui   $t0, 0xA026
    lui   $t1, 0xFE00
    sw    $t1, 0($t0)               /* byte[0] = 0xFE (end marker, 0 channels!) */
    ori   $t1, $zero, 0x0001
    sw    $t1, 0x003C($t0)          /* byte[63] = 0x01 (safe Joybus arm) */
    /* Warm up .Lk_si_rd64b once, then re-arm and measure */
    jal   .Lk_si_wr64b
    nop
    jal   .Lk_si_rd64b
    nop
    jal   .Lk_si_wr64b
    nop
    jal   .Lk_si_rd64b
    nop
    EMIT  $v0

    /* Clean PIF RAM back to all-zero (ctrl=0x00) */
    lui   $t0, 0xA026
    sw    $zero, 0($t0)
    sw    $zero, 0x003C($t0)
    jal   .Lk_si_wr64b
    nop

    /* ---------------------------------------------------------------------
     * Case 4907 (8 records): Direct PIF, DPC_CLOCK/Count Ratio & Tandem CPU+DMA
     * --------------------------------------------------------------------- */
    /* 4907.0: 4x Direct CPU LW from PIF RAM 0xBFC0_07C0 */
    jal   .Lk_4907_pif_rd
    ori   $a0, $zero, 1             /* warm up */
    jal   .Lk_4907_pif_rd
    ori   $a0, $zero, 4
    EMIT  $v0

    /* 4907.1: 4x Direct CPU SW (0x00000000) to PIF RAM 0xBFC0_07C0 + poll IO_BUSY */
    jal   .Lk_4907_pif_wr
    ori   $a0, $zero, 1             /* warm up */
    jal   .Lk_4907_pif_wr
    ori   $a0, $zero, 4
    EMIT  $v0

    /* 4907.2..3: DPC_CLOCK delta & CP0 Count delta across identical 1024-iter ALU loop */
    jal   .Lk_4907_ratio
    ori   $a0, $zero, 4             /* warm up */
    jal   .Lk_4907_ratio
    ori   $a0, $zero, 1024
    EMIT  $v0                       /* 4907.2: DPC_CLOCK delta (24-bit masked) */
    EMIT  $v1                       /* 4907.3: CP0 Count delta */

    /* 4907.4: Tandem 256x cached ALU during active 4KB PI DMA */
    jal   .Lk_4907_pi_alu
    ori   $a0, $zero, 4             /* warm up */
    jal   .Lk_4907_pi_alu
    ori   $a0, $zero, 256
    EMIT  $v0

    /* 4907.5: Tandem 32x uncached RDRAM LW during active 4KB PI DMA */
    jal   .Lk_4907_pi_lw
    ori   $a0, $zero, 2             /* warm up */
    jal   .Lk_4907_pi_lw
    ori   $a0, $zero, 32
    EMIT  $v0

    /* 4907.6: Control — 32x uncached RDRAM LW with PI DMA IDLE */
    lui   $s2, 0xA020
    MEASURE .Lk_4901_4, 32

    /* 4907.7: Tandem 256x cached ALU during active 4KB SP DMA */
    jal   .Lk_4907_sp_alu
    ori   $a0, $zero, 4             /* warm up */
    jal   .Lk_4907_sp_alu
    ori   $a0, $zero, 256
    EMIT  $v0

    /* ---------------------------------------------------------------------
     * Case 4908 (8 records): COP0 / Cycle Visibility & Unpinned Edge Cases
     * --------------------------------------------------------------------- */
    /* 4908.0: CP0 Count tick rate — 64x (4 NOPs + loop) */
    MEASURE .Lk_4908_0, 64

    /* 4908.1: MTC0 Wired -> MFC0 Random visibility (warm up + measure) */
    jal   .Lk_4908_1
    nop
    jal   .Lk_4908_1
    nop
    EMIT  $v0

    /* 4908.2: MTC0 Compare -> Cause.IP7 assertion latency (warm up + measure) */
    jal   .Lk_4908_2
    nop
    jal   .Lk_4908_2
    nop
    EMIT  $v0

    /* 4908.3: MFC0 Cause I-cache lookahead (prefetch_mfc0_next) */
    jal   .Lk_4908_3
    nop
    EMIT  $v0

    /* 4908.4: Posted SW SP_STATUS=8 -> MFC0 Cause.IP2 visibility gap mask (0..31) */
    jal   .Lk_4908_4
    nop
    EMIT  $v0

    /* 4908.5: Posted SW MI_INTR_MASK=1 -> MFC0 Cause.IP2 visibility gap mask (0..31) */
    jal   .Lk_4908_5
    nop
    EMIT  $v0

    /* 4908.6: cycle::before_uncached_store visibility mask (d = 1..4) */
    jal   .Lk_4908_6
    nop
    EMIT  $v0

    /* 4908.7: cycle::before_cache self-invalidating I-line (+4 / +8 opcodes) */
    jal   .Lk_4908_7
    nop
    EMIT  $v0

    /* ---------------------------------------------------------------------
     * Epilogue: clean all peripherals, restore COP0/FCSR & callee-saved regs
     * --------------------------------------------------------------------- */
    CLEAR_MI_SP
    lui   $t0, 0xA440
    sw    $zero, 0x0000($t0)
    sw    $zero, 0x0010($t0)
    lui   $t0, 0xA460
    ori   $t1, $zero, 3
    sw    $t1, 0x0010($t0)          /* PI_STATUS: RESET | CLR_INTR */
    lui   $t0, 0xA480
    sw    $zero, 0x0018($t0)        /* SI_STATUS: clear IRQ */
    mtc0  $zero, $6                 /* Wired = 0 */

    lw    $t0, 44($sp)
    ctc1  $t0, $31                  /* restore FCSR */
    lw    $t0, 40($sp)
    mtc0  $t0, $11                  /* restore Compare (clears IP7) */
    lw    $t0, 36($sp)
    mtc0  $t0, $12                  /* restore Status */
    nop
    nop
    nop

    lw    $s0,  0($sp)
    lw    $s1,  4($sp)
    lw    $s2,  8($sp)
    lw    $s3, 12($sp)
    lw    $s4, 16($sp)
    lw    $s5, 20($sp)
    lw    $s6, 24($sp)
    lw    $s7, 28($sp)
    lw    $ra, 32($sp)
    jr    $ra
    addiu $sp, $sp, 64

/* =========================================================================
 * Timed Loop Kernels (all 32-byte aligned for clean I-cache behavior)
 * ========================================================================= */

/* --- 4900 kernels --- */
    .balign 32
.Lk_4900_0:                         /* C(NOP, NOP) */
    mfc0  $t8, $9
    nop
1:  nop
    nop
    .rept 24
    nop
    .endr
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4900_1:                         /* C(SW_SP, NOP) */
    mfc0  $t8, $9
    nop
1:  sw    $s3, 0x10($s0)            /* SP_STATUS = CLR_INTR (posted C-Bus) */
    nop
    .rept 24
    nop
    .endr
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4900_2:                         /* C(NOP, LW_SP) */
    mfc0  $t8, $9
    nop
1:  nop
    lw    $t2, 0x10($s0)            /* LW SP_STATUS */
    .rept 24
    nop
    .endr
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4900_3:                         /* C(SW_SP, LW_SP) gap=0 */
    mfc0  $t8, $9
    nop
1:  sw    $s3, 0x10($s0)            /* posted SP_STATUS = 8 */
    lw    $t2, 0x10($s0)            /* immediate LW SP_STATUS */
    .rept 24
    nop
    .endr
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4900_4:                         /* C(SW_MI, NOP) */
    mfc0  $t8, $9
    nop
1:  sw    $s4, 0x0C($s1)            /* MI_INTR_MASK = CLR_SP (posted MI) */
    nop
    .rept 24
    nop
    .endr
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4900_5:                         /* C(NOP, LW_MI) */
    mfc0  $t8, $9
    nop
1:  nop
    lw    $t2, 0x08($s1)            /* LW MI_INTR */
    .rept 24
    nop
    .endr
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4900_6:                         /* C(SW_MI, LW_MI) gap=0 */
    mfc0  $t8, $9
    nop
1:  sw    $s4, 0x0C($s1)            /* posted MI_INTR_MASK = 1 */
    lw    $t2, 0x08($s1)            /* immediate LW MI_INTR */
    .rept 24
    nop
    .endr
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4900_7:                         /* C(SW_SP, gap=8, LW_SP) */
    mfc0  $t8, $9
    nop
1:  sw    $s3, 0x10($s0)            /* posted SP_STATUS = 8 */
    .rept 8
    nop
    .endr
    lw    $t2, 0x10($s0)            /* LW SP_STATUS after 8 NOPs */
    .rept 16
    nop
    .endr
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4900_8:                         /* 4-entry write buffer slack */
    mfc0  $t8, $9
    nop
1:  sw    $s5,  0($s2)
    sw    $s5,  4($s2)
    sw    $s5,  8($s2)
    sw    $s5, 12($s2)
    .rept 32
    nop
    .endr
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4900_9:                         /* 8 back-to-back uncached RDRAM SW */
    mfc0  $t8, $9
    nop
1:  sw    $s5,  0($s2)
    sw    $s5,  4($s2)
    sw    $s5,  8($s2)
    sw    $s5, 12($s2)
    sw    $s5, 16($s2)
    sw    $s5, 20($s2)
    sw    $s5, 24($s2)
    sw    $s5, 28($s2)
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4900_10:                        /* 8 back-to-back failed SC (ll_bit=0) */
    mfc0  $t8, $9
    nop
1:  sc    $t2,  0($s2)
    sc    $t2,  4($s2)
    sc    $t2,  8($s2)
    sc    $t2, 12($s2)
    sc    $t2, 16($s2)
    sc    $t2, 20($s2)
    sc    $t2, 24($s2)
    sc    $t2, 28($s2)
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4900_11:                        /* 5 back-to-back posted SW SP_STATUS (FIFO overflow) */
    mfc0  $t8, $9
    nop
1:  sw    $s3, 0x10($s0)
    sw    $s3, 0x10($s0)
    sw    $s3, 0x10($s0)
    sw    $s3, 0x10($s0)
    sw    $s3, 0x10($s0)
    .rept 32
    nop
    .endr
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

/* --- 4901 kernels --- */
    .balign 32
.Lk_4901_0:                         /* uncached LW even word lane (+0) */
    mfc0  $t8, $9
    nop
1:  lw    $t1, 0($s2)
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4901_1:                         /* uncached LW odd word lane (+4) */
    mfc0  $t8, $9
    nop
1:  lw    $t1, 4($s2)
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4901_2:                         /* uncached LD 64-bit dual-lane (+0) */
    mfc0  $t8, $9
    nop
1:  ld    $t1, 0($s2)
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4901_3:                         /* uncached LW $zero */
    mfc0  $t8, $9
    nop
1:  lw    $zero, 0($s2)
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4901_4:                         /* uncached LW same row */
    mfc0  $t8, $9
    nop
1:  lw    $t1, 0($s2)
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4901_5:                         /* uncached LW alternating Row 0 <-> Row 1 Bank 2 */
    mfc0  $t8, $9
    nop
1:  lw    $t1, 0($s2)
    lw    $t2, 0x0800($s2)
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4901_6:                         /* uncached LW alternating Bank 2 <-> Bank 3 */
    mfc0  $t8, $9
    nop
1:  lw    $t1, 0($s2)
    lw    $t2, 0($s3)
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4901_vi:                        /* uncached LW from $s5 with VI active */
    mfc0  $t8, $9
    nop
1:  lw    $t1, 0($s5)
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

/* --- 4902 kernels --- */
    .balign 32
.L_inval_d_64:                      /* invalidate 64 D-cache lines starting at $s0 */
    move  $t0, $s0
    ori   $t1, $zero, 64
1:  cache 0x01, 0($t0)              /* Index_Writeback_Invalidate_D */
    addiu $t0, $t0, 16
    addiu $t1, $t1, -1
    bne   $t1, $zero, 1b
    nop
    jr    $ra
    sync

    .balign 32
.Lk_4902_0:                         /* D-cache HIT LW */
    mfc0  $t8, $9
    nop
1:  lw    $t1, 0($s0)
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4902_1:                         /* D-cache HIT SW */
    mfc0  $t8, $9
    nop
1:  sw    $t1, 0($s0)
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4902_2:                         /* D-cache CLEAN MISS 16B sequential stride */
    move  $t0, $s0
    mfc0  $t8, $9
    nop
1:  lw    $t1, 0($t0)
    addiu $t0, $t0, 16
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4902_3:                         /* D-cache CLEAN MISS 8 KiB conflict */
    mfc0  $t8, $9
    nop
1:  lw    $t1, 0($s0)
    lw    $t2, 0($s1)
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4902_4:                         /* D-cache DIRTY MISS + WRITEBACK 8 KiB conflict */
    mfc0  $t8, $9
    nop
1:  sw    $a0, 0($s0)
    sw    $a0, 0($s1)
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4902_5:                         /* 64x Hit_Writeback_Invalidate_D (0x15) */
    move  $t0, $s0
    mfc0  $t8, $9
    nop
1:  cache 0x15, 0($t0)
    addiu $t0, $t0, 16
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4902_7:                         /* 64x Create_Dirty_Exclusive_D (0x0D) */
    move  $t0, $s0
    mfc0  $t8, $9
    nop
1:  cache 0x0D, 0($t0)
    addiu $t0, $t0, 16
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4902_icache:                    /* Call 64-line sled at $s2 (0x8024_0000) */
    move  $t6, $ra
    mfc0  $t8, $9
    nop
    jalr  $ra, $s2
    nop
    mfc0  $t9, $9
    nop
    jr    $t6
    subu  $v0, $t9, $t8

/* --- 4903 kernels --- */
    .balign 32
.Lk_4903_0:                         /* Pure 4-ALU baseline */
    mfc0  $t8, $9
    nop
1:  addu  $t1, $s1, $s2
    addu  $t2, $s1, $s2
    addu  $t3, $s1, $s2
    addu  $t4, $s1, $s2
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4903_1:                         /* Load-use hazard */
    mfc0  $t8, $9
    nop
1:  lw    $t1, 0($s0)
    addu  $t2, $t1, $zero
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4903_2:                         /* Load non-dependent control */
    mfc0  $t8, $9
    nop
1:  lw    $t1, 0($s0)
    addu  $t2, $s1, $zero
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4903_3:                         /* MULT + MFLO */
    mfc0  $t8, $9
    nop
1:  mult  $s1, $s2
    mflo  $t3
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4903_4:                         /* DMULT + MFLO */
    mfc0  $t8, $9
    nop
1:  dmult $s3, $s4
    mflo  $t3
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4903_5:                         /* DIV + MFLO */
    mfc0  $t8, $9
    nop
1:  div   $zero, $s1, $s2
    mflo  $t3
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4903_6:                         /* DDIV + MFLO */
    mfc0  $t8, $9
    nop
1:  ddiv  $zero, $s3, $s4
    mflo  $t3
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4903_7:                         /* MULT + 4 independent ALU + MFLO */
    mfc0  $t8, $9
    nop
1:  mult  $s1, $s2
    addu  $t1, $s1, $s2
    addu  $t2, $s1, $s2
    addu  $t4, $s1, $s2
    addu  $t5, $s1, $s2
    mflo  $t3
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4903_8:                         /* Untaken BEQL (nullifies delay slot) */
    mfc0  $t8, $9
    nop
1:  beql  $s1, $s2, 2f              /* $s1 != $s2 -> untaken! */
    nop
2:  addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4903_9:                         /* MTC0 Compare stall */
    mfc0  $t8, $9
    nop
1:  mtc0  $s5, $11
    nop
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

/* --- 4904 FPU kernels --- */
    .balign 32
.Lk_4904_0:
    mfc0  $t8, $9
    nop
1:  add.s $f6, $f2, $f4
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4904_1:
    mfc0  $t8, $9
    nop
1:  mul.s $f6, $f2, $f4
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4904_2:
    mfc0  $t8, $9
    nop
1:  mul.s $f6, $f2, $f8             /* 1.5 * 2.0 (power of 2) */
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4904_3:
    mfc0  $t8, $9
    nop
1:  mul.d $f10, $f12, $f14
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4904_4:
    mfc0  $t8, $9
    nop
1:  div.s $f6, $f2, $f4
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4904_5:
    mfc0  $t8, $9
    nop
1:  sqrt.s $f6, $f2
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4904_6:
    mfc0  $t8, $9
    nop
1:  div.d $f10, $f12, $f14
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4904_7:
    mfc0  $t8, $9
    nop
1:  sqrt.d $f10, $f12
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4904_8:
    mfc0  $t8, $9
    nop
1:  div.s $f6, $f0, $f4             /* 0.0 / 1.25 (zero early exit) */
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4904_9:                         /* Dependent ADD.S -> ADD.S chain */
    mfc0  $t8, $9
    nop
1:  add.s $f6, $f2, $f4
    add.s $f16, $f6, $f4
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

/* --- 4905 Bus & MMIO kernels --- */
    .balign 32
.Lk_4905_lw:
    mfc0  $t8, $9
    nop
1:  lw    $t1, 0($s5)
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4905_sw:
    ori   $t1, $zero, 0x1234
    mfc0  $t8, $9
    nop
1:  sw    $t1, 0($s5)
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

/* --- 4906 DMA helpers (all strictly bounded) --- */
    .balign 32
.L_pi_wait:
    lui   $t0, 0xA460
    lui   $t1, 0x0004               /* 262,144 spins */
1:  lw    $t2, 0x0010($t0)
    andi  $t2, $t2, 3
    beq   $t2, $zero, 2f
    addiu $t1, $t1, -1
    bne   $t1, $zero, 1b
    nop
2:  jr    $ra
    nop

    .balign 32
.Lk_pi_dma:                         /* $a1 = PI_WR_LEN (bytes - 1) */
    lui   $t0, 0xA460
    lui   $t3, 0x0026
    ori   $t3, $t3, 0x1000          /* DRAM = 0x0026_1000 */
    lui   $t4, 0x1001               /* CART = 0x1001_0000 (sentinel, read-only) */
    lui   $t1, 0x0004
    mfc0  $t8, $9
    nop
    sw    $t3, 0x0000($t0)          /* PI_DRAM_ADDR */
    sw    $t4, 0x0004($t0)          /* PI_CART_ADDR */
    sw    $a1, 0x000C($t0)          /* PI_WR_LEN (Cart -> RDRAM) */
1:  lw    $t2, 0x0010($t0)
    andi  $t2, $t2, 3
    beq   $t2, $zero, 2f
    addiu $t1, $t1, -1
    bne   $t1, $zero, 1b
    nop
2:  mfc0  $t9, $9
    nop
    ori   $t2, $zero, 2
    sw    $t2, 0x0010($t0)          /* PI_STATUS: CLR_INTR */
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_sp_dma_rd:                      /* $a0 = iters, $a1 = SP_RD_LEN */
    lui   $t0, 0xA404
    ori   $t3, $zero, 0x0800        /* SP DMEM +0x800 */
    lui   $t4, 0x0026
    ori   $t4, $t4, 0x2000          /* DRAM = 0x0026_2000 */
    mfc0  $t8, $9
    nop
1:  sw    $t3, 0x0000($t0)          /* SP_MEM_ADDR */
    sw    $t4, 0x0004($t0)          /* SP_DRAM_ADDR */
    sw    $a1, 0x0008($t0)          /* SP_RD_LEN (RDRAM -> DMEM) */
    lui   $t1, 0x0004
2:  lw    $t2, 0x0010($t0)
    andi  $t2, $t2, 0x000C          /* DMA_BUSY | DMA_FULL */
    beq   $t2, $zero, 3f
    addiu $t1, $t1, -1
    bne   $t1, $zero, 2b
    nop
3:  addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_sp_dma_wr:                      /* $a0 = iters, $a1 = SP_WR_LEN */
    lui   $t0, 0xA404
    ori   $t3, $zero, 0x0800
    lui   $t4, 0x0026
    ori   $t4, $t4, 0x2000
    mfc0  $t8, $9
    nop
1:  sw    $t3, 0x0000($t0)
    sw    $t4, 0x0004($t0)
    sw    $a1, 0x000C($t0)          /* SP_WR_LEN (DMEM -> RDRAM) */
    lui   $t1, 0x0004
2:  lw    $t2, 0x0010($t0)
    andi  $t2, $t2, 0x000C
    beq   $t2, $zero, 3f
    addiu $t1, $t1, -1
    bne   $t1, $zero, 2b
    nop
3:  addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_si_wr64b:
    lui   $t0, 0xA480
    lui   $t3, 0x0026               /* DRAM = 0x0026_0000 */
    lui   $t4, 0x1FC0
    ori   $t4, $t4, 0x07C0
    lui   $t1, 0x0004
    mfc0  $t8, $9
    nop
    sw    $t3, 0x0000($t0)          /* SI_DRAM_ADDR */
    sw    $t4, 0x0010($t0)          /* SI_PIF_AD_WR64B */
1:  lw    $t2, 0x0018($t0)
    andi  $t2, $t2, 3
    beq   $t2, $zero, 2f
    addiu $t1, $t1, -1
    bne   $t1, $zero, 1b
    nop
2:  mfc0  $t9, $9
    nop
    sw    $zero, 0x0018($t0)        /* clear SI IRQ */
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_si_rd64b:
    lui   $t0, 0xA480
    lui   $t3, 0x0026
    ori   $t3, $t3, 0x0100          /* DRAM = 0x0026_0100 */
    lui   $t4, 0x1FC0
    ori   $t4, $t4, 0x07C0
    lui   $t1, 0x0004
    mfc0  $t8, $9
    nop
    sw    $t3, 0x0000($t0)          /* SI_DRAM_ADDR */
    sw    $t4, 0x0004($t0)          /* SI_PIF_AD_RD64B */
1:  lw    $t2, 0x0018($t0)
    andi  $t2, $t2, 3
    beq   $t2, $zero, 2f
    addiu $t1, $t1, -1
    bne   $t1, $zero, 1b
    nop
2:  mfc0  $t9, $9
    nop
    sw    $zero, 0x0018($t0)        /* clear SI IRQ */
    jr    $ra
    subu  $v0, $t9, $t8

/* --- 4907 kernels --- */
    .balign 32
.Lk_4907_pif_rd:
    lui   $t0, 0xA480
    lui   $t3, 0xBFC0
    ori   $t3, $t3, 0x07C0
    mfc0  $t8, $9
    nop
1:  lui   $t1, 0x0004
2:  lw    $t2, 0x0018($t0)
    andi  $t2, $t2, 3
    beq   $t2, $zero, 3f
    addiu $t1, $t1, -1
    bne   $t1, $zero, 2b
    nop
3:  lw    $t4, 0($t3)               /* direct PIF RAM word read */
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4907_pif_wr:
    lui   $t0, 0xA480
    lui   $t3, 0xBFC0
    ori   $t3, $t3, 0x07C0
    mfc0  $t8, $9
    nop
1:  sw    $zero, 0($t3)             /* direct PIF RAM word 0 write (safe) */
    lui   $t1, 0x0004
2:  lw    $t2, 0x0018($t0)
    andi  $t2, $t2, 3
    beq   $t2, $zero, 3f
    addiu $t1, $t1, -1
    bne   $t1, $zero, 2b
    nop
3:  addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4907_ratio:
    lui   $t0, 0xA410               /* DP regs: +0x10 = DPC_CLOCK */
    lw    $t4, 0x0010($t0)
    mfc0  $t8, $9
    nop
1:  addu  $t1, $t2, $t3
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    lw    $t5, 0x0010($t0)
    nop
    subu  $v0, $t5, $t4
    lui   $t6, 0x00FF
    ori   $t6, $t6, 0xFFFF
    and   $v0, $v0, $t6             /* 24-bit DPC_CLOCK delta */
    jr    $ra
    subu  $v1, $t9, $t8             /* CP0 Count delta */

    .balign 32
.Lk_4907_pi_alu:                    /* 256x cached ALU during active 4KB PI DMA */
    lui   $t0, 0xA460
    lui   $t3, 0x0026
    ori   $t3, $t3, 0x1000
    lui   $t4, 0x1001
    ori   $t5, $zero, 4095
    sw    $t3, 0x0000($t0)
    sw    $t4, 0x0004($t0)
    sw    $t5, 0x000C($t0)          /* launch 4KB PI DMA */
    mfc0  $t8, $9
    nop
1:  addu  $t1, $t2, $t3
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    /* Drain PI DMA cleanly outside timed region */
    lui   $t1, 0x0004
2:  lw    $t2, 0x0010($t0)
    andi  $t2, $t2, 3
    beq   $t2, $zero, 3f
    addiu $t1, $t1, -1
    bne   $t1, $zero, 2b
    nop
3:  ori   $t2, $zero, 2
    sw    $t2, 0x0010($t0)
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4907_pi_lw:                     /* 32x uncached RDRAM LW during active 4KB PI DMA */
    lui   $t0, 0xA460
    lui   $t3, 0x0026
    ori   $t3, $t3, 0x1000
    lui   $t4, 0x1001
    ori   $t5, $zero, 4095
    lui   $t6, 0xA020
    sw    $t3, 0x0000($t0)
    sw    $t4, 0x0004($t0)
    sw    $t5, 0x000C($t0)          /* launch 4KB PI DMA */
    mfc0  $t8, $9
    nop
1:  lw    $t7, 0($t6)
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    lui   $t1, 0x0004
2:  lw    $t2, 0x0010($t0)
    andi  $t2, $t2, 3
    beq   $t2, $zero, 3f
    addiu $t1, $t1, -1
    bne   $t1, $zero, 2b
    nop
3:  ori   $t2, $zero, 2
    sw    $t2, 0x0010($t0)
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4907_sp_alu:                    /* 256x cached ALU during active 4KB SP DMA */
    lui   $t0, 0xA404
    ori   $t3, $zero, 0x0800
    lui   $t4, 0x0026
    ori   $t4, $t4, 0x2000
    ori   $t5, $zero, 2047          /* 2KB fits cleanly in upper DMEM 0x0800..0x0FFF */
    sw    $t3, 0x0000($t0)
    sw    $t4, 0x0004($t0)
    sw    $t5, 0x0008($t0)          /* launch 2KB SP DMA */
    mfc0  $t8, $9
    nop
1:  addu  $t1, $t2, $t3
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    lui   $t1, 0x0004
2:  lw    $t2, 0x0010($t0)
    andi  $t2, $t2, 0x000C
    beq   $t2, $zero, 3f
    addiu $t1, $t1, -1
    bne   $t1, $zero, 2b
    nop
3:  jr    $ra
    subu  $v0, $t9, $t8

/* --- 4908 kernels --- */
    .balign 32
.Lk_4908_0:                         /* Count tick rate calibration (4 NOPs/iter) */
    mfc0  $t8, $9
    nop
1:  nop
    nop
    nop
    nop
    addiu $a0, $a0, -1
    bne   $a0, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8

    .balign 32
.Lk_4908_1:                         /* MTC0 Wired -> MFC0 Random visibility */
    mtc0  $zero, $6                 /* Wired = 0 */
    nop
    nop
    ori   $t0, $zero, 64            /* bounded spin until Random == 20 (7 insns/iter, gcd(7,32)=1) */
1:  mfc0  $t1, $1
    nop
    xori  $t2, $t1, 20
    beq   $t2, $zero, 2f
    addiu $t0, $t0, -1
    bne   $t0, $zero, 1b
    nop
2:  ori   $t6, $zero, 8
    mtc0  $t6, $6                   /* Wired = 8 */
    mfc0  $t2, $1                   /* slot +0 */
    mfc0  $t3, $1                   /* slot +1 */
    mfc0  $t4, $1                   /* slot +2 */
    mfc0  $t5, $1                   /* slot +3 */
    mtc0  $zero, $6                 /* restore Wired = 0 */
    /* Pack raw 4 bytes: (r0 << 24) | (r1 << 16) | (r2 << 8) | r3 */
    andi  $t2, $t2, 0xFF
    andi  $t3, $t3, 0xFF
    andi  $t4, $t4, 0xFF
    andi  $t5, $t5, 0xFF
    sll   $t2, $t2, 24
    sll   $t3, $t3, 16
    sll   $t4, $t4, 8
    or    $v0, $t2, $t3
    or    $v0, $v0, $t4
    jr    $ra
    or    $v0, $v0, $t5

    .balign 32
.Lk_4908_2:                         /* MTC0 Compare -> Cause.IP7 assertion latency */
    mfc0  $t0, $9
    addiu $t1, $t0, -1
    mtc0  $t1, $11                  /* clear IP7 */
    nop
    nop
    mfc0  $t0, $9
    addiu $t1, $t0, 32              /* target Compare = Count + 32 */
    mtc0  $t1, $11
    ori   $t2, $zero, 256           /* bounded 256 spins */
    ori   $t5, $zero, 0
1:  mfc0  $t3, $13                  /* Cause */
    mfc0  $t4, $9                   /* Count */
    andi  $t3, $t3, 0x8000          /* IP7 */
    bne   $t3, $zero, 2f
    addiu $t2, $t2, -1
    bne   $t2, $zero, 1b
    nop
    lui   $v0, 0x0000
    ori   $v0, $v0, 0xFFFF          /* not asserted */
    b     3f
    nop
2:  subu  $t4, $t4, $t1             /* Count_hit - target */
    andi  $t4, $t4, 0xFFFF
    lui   $v0, 0x0001
    or    $v0, $v0, $t4
3:  mfc0  $t0, $9
    addiu $t0, $t0, -1
    mtc0  $t0, $11                  /* clear IP7 */
    nop
    jr    $ra
    nop

    .balign 32
.Lk_4908_3:                         /* MFC0 Cause I-cache lookahead (prefetch_mfc0_next) */
    move  $t7, $ra
    /* Build 2-line (64B) stub at 0x8025_0000:
     * Line 0 (+0x00..+0x1F):
     *   +0x00: mfc0 $t8, $9
     *   +0x04: nop
     *   +0x08: nop
     *   +0x0C: sw   $a1, 0x10($a0)   (SP_STATUS = 8; d=4 insns before +0x1C!)
     *   +0x10: nop
     *   +0x14: nop
     *   +0x18: nop
     *   +0x1C: mfc0 $v1, $13         (last word of Line 0!)
     * Line 1 (+0x20..+0x3F):
     *   +0x20: mfc0 $t9, $9
     *   +0x24: nop
     *   +0x28: jr   $ra
     *   +0x2C: subu $v0, $t9, $t8
     */
    lui   $t0, 0x8025
    lui   $t1, 0x4018
    ori   $t1, $t1, 0x4800          /* mfc0 $t8, $9 */
    sw    $t1, 0x00($t0)
    sw    $zero, 0x04($t0)
    sw    $zero, 0x08($t0)
    lui   $t1, 0xAC85
    ori   $t1, $t1, 0x0010          /* sw $a1, 0x10($a0) */
    sw    $t1, 0x0C($t0)
    sw    $zero, 0x10($t0)
    sw    $zero, 0x14($t0)
    sw    $zero, 0x18($t0)
    lui   $t1, 0x4003
    ori   $t1, $t1, 0x6800          /* mfc0 $v1, $13 */
    sw    $t1, 0x1C($t0)
    lui   $t1, 0x4019
    ori   $t1, $t1, 0x4800          /* mfc0 $t9, $9 */
    sw    $t1, 0x20($t0)
    sw    $zero, 0x24($t0)
    lui   $t1, 0x03E0
    ori   $t1, $t1, 0x0008          /* jr $ra */
    sw    $t1, 0x28($t0)
    lui   $t1, 0x0338
    ori   $t1, $t1, 0x1023          /* subu $v0, $t9, $t8 */
    sw    $t1, 0x2C($t0)
    /* Sync D-cache -> RDRAM and invalidate I-cache for both lines */
    cache 0x19, 0x00($t0)
    cache 0x19, 0x10($t0)
    cache 0x19, 0x20($t0)
    cache 0x19, 0x30($t0)
    sync
    cache 0x10, 0x00($t0)
    cache 0x10, 0x20($t0)
    sync

    /* Trial A: HOT Line 0 & HOT Line 1 */
    /* First call warms both lines */
    lui   $a0, 0xA404
    ori   $a1, $zero, 8
    jalr  $ra, $t0
    nop
    /* Arm MI.SP=1, MI_INTR_MASK=SP */
    lui   $t2, 0xA404
    ori   $t3, $zero, 0x0010        /* SET_INTR */
    sw    $t3, 0x0010($t2)
    lui   $t2, 0xA430
    ori   $t3, $zero, 0x0556        /* enable SP mask only */
    sw    $t3, 0x000C($t2)
    .rept 32
    nop
    .endr
    lui   $t0, 0x8025
    lui   $a0, 0xA404
    ori   $a1, $zero, 8
    jalr  $ra, $t0
    nop
    andi  $t4, $v1, 0x0400          /* hot Cause.IP2 */
    sltu  $t4, $zero, $t4           /* 1 if hot IP2 high */

    /* Trial B: HOT Line 0, COLD Line 1 */
    lui   $t2, 0xA404
    ori   $t3, $zero, 0x0010
    sw    $t3, 0x0010($t2)
    lui   $t2, 0xA430
    ori   $t3, $zero, 0x0556
    sw    $t3, 0x000C($t2)
    .rept 32
    nop
    .endr
    lui   $t0, 0x8025
    cache 0x10, 0x20($t0)           /* invalidate ONLY Line 1! */
    sync
    lui   $a0, 0xA404
    ori   $a1, $zero, 8
    jalr  $ra, $t0
    nop
    andi  $t5, $v1, 0x0400          /* cold Cause.IP2 */
    sltu  $t5, $zero, $t5           /* 1 if cold IP2 high */
    /* Pack: (cold_count_delta << 16) | (hot_ip2 << 1) | cold_ip2 */
    andi  $v0, $v0, 0xFFFF
    sll   $v0, $v0, 16
    sll   $t4, $t4, 1
    or    $v0, $v0, $t4
    or    $v0, $v0, $t5
    CLEAR_MI_SP
    .rept 32
    nop
    .endr
    jr    $t7
    nop

    .balign 32
.Lk_4908_4:                         /* Posted SW SP_STATUS=8 -> Cause.IP2 gap mask 0..31 */
    move  $t7, $ra
    ori   $s5, $zero, 0             /* result bitmask */
    ori   $s6, $zero, 0             /* k = 0..31 */
    lui   $t0, 0x8025
    ori   $t0, $t0, 0x0100          /* stub base 0x8025_0100 */
.L_gap4_loop:
    /* Build stub: [sw $a1, 0x10($a0); k x nop; mfc0 $v0, $13; jr $ra; nop] */
    move  $t1, $t0
    lui   $t2, 0xAC85
    ori   $t2, $t2, 0x0010          /* sw $a1, 0x10($a0) */
    sw    $t2, 0($t1)
    addiu $t1, $t1, 4
    move  $t3, $s6
    beq   $t3, $zero, 2f
    nop
1:  sw    $zero, 0($t1)
    addiu $t1, $t1, 4
    addiu $t3, $t3, -1
    bne   $t3, $zero, 1b
    nop
2:  lui   $t2, 0x4002
    ori   $t2, $t2, 0x6800          /* mfc0 $v0, $13 */
    sw    $t2, 0($t1)
    lui   $t2, 0x03E0
    ori   $t2, $t2, 0x0008          /* jr $ra */
    sw    $t2, 4($t1)
    sw    $zero, 8($t1)
    /* Sync 160B (10 D-lines / 5 I-lines) and prefill I-cache! */
    move  $t1, $t0
    ori   $t3, $zero, 10
3:  cache 0x19, 0($t1)
    addiu $t1, $t1, 16
    addiu $t3, $t3, -1
    bne   $t3, $zero, 3b
    nop
    sync
    move  $t1, $t0
    ori   $t3, $zero, 5
4:  cache 0x10, 0($t1)              /* Hit_Invalidate_I */
    addiu $t1, $t1, 32
    addiu $t3, $t3, -1
    bne   $t3, $zero, 4b
    nop
    sync
    /* Warm stub into I-cache using harmless uncached RDRAM target 0xA026_3000 */
    lui   $a0, 0xA026
    ori   $a0, $a0, 0x3000
    ori   $a1, $zero, 0
    jalr  $ra, $t0
    nop
    /* Arm MI.SP=1 and MI_INTR_MASK=SP */
    lui   $t2, 0xA404
    ori   $t3, $zero, 0x0010
    sw    $t3, 0x0010($t2)
    lui   $t2, 0xA430
    ori   $t3, $zero, 0x0556
    sw    $t3, 0x000C($t2)
    .rept 32
    nop
    .endr
    lui   $a0, 0xA404
    ori   $a1, $zero, 8
    jalr  $ra, $t0
    nop
    andi  $v0, $v0, 0x0400
    beq   $v0, $zero, 5f
    nop
    ori   $t2, $zero, 1
    sllv  $t2, $t2, $s6
    or    $s5, $s5, $t2
5:  .rept 32
    nop
    .endr
    addiu $s6, $s6, 1
    sltiu $t2, $s6, 32
    bne   $t2, $zero, .L_gap4_loop
    nop
    CLEAR_MI_SP
    .rept 32
    nop
    .endr
    jr    $t7
    move  $v0, $s5

    .balign 32
.Lk_4908_5:                         /* Posted SW MI_INTR_MASK=1 -> Cause.IP2 gap mask 0..31 */
    move  $t7, $ra
    ori   $s5, $zero, 0
    ori   $s6, $zero, 0
    lui   $t0, 0x8025
    ori   $t0, $t0, 0x0100
.L_gap5_loop:
    move  $t1, $t0
    lui   $t2, 0xAC85
    ori   $t2, $t2, 0x000C          /* sw $a1, 0x0C($a0) (MI_INTR_MASK) */
    sw    $t2, 0($t1)
    addiu $t1, $t1, 4
    move  $t3, $s6
    beq   $t3, $zero, 2f
    nop
1:  sw    $zero, 0($t1)
    addiu $t1, $t1, 4
    addiu $t3, $t3, -1
    bne   $t3, $zero, 1b
    nop
2:  lui   $t2, 0x4002
    ori   $t2, $t2, 0x6800          /* mfc0 $v0, $13 */
    sw    $t2, 0($t1)
    lui   $t2, 0x03E0
    ori   $t2, $t2, 0x0008          /* jr $ra */
    sw    $t2, 4($t1)
    sw    $zero, 8($t1)
    move  $t1, $t0
    ori   $t3, $zero, 10
3:  cache 0x19, 0($t1)
    addiu $t1, $t1, 16
    addiu $t3, $t3, -1
    bne   $t3, $zero, 3b
    nop
    sync
    move  $t1, $t0
    ori   $t3, $zero, 5
4:  cache 0x10, 0($t1)
    addiu $t1, $t1, 32
    addiu $t3, $t3, -1
    bne   $t3, $zero, 4b
    nop
    sync
    /* Warm stub into I-cache using harmless uncached RDRAM target 0xA026_3000 */
    lui   $a0, 0xA026
    ori   $a0, $a0, 0x3000
    ori   $a1, $zero, 0
    jalr  $ra, $t0
    nop
    lui   $t2, 0xA404
    ori   $t3, $zero, 0x0010
    sw    $t3, 0x0010($t2)
    lui   $t2, 0xA430
    ori   $t3, $zero, 0x0556
    sw    $t3, 0x000C($t2)
    .rept 32
    nop
    .endr
    lui   $a0, 0xA430
    ori   $a1, $zero, 1             /* CLR_SP mask */
    jalr  $ra, $t0
    nop
    andi  $v0, $v0, 0x0400
    beq   $v0, $zero, 5f
    nop
    ori   $t2, $zero, 1
    sllv  $t2, $t2, $s6
    or    $s5, $s5, $t2
5:  .rept 32
    nop
    .endr
    addiu $s6, $s6, 1
    sltiu $t2, $s6, 32
    bne   $t2, $zero, .L_gap5_loop
    nop
    CLEAR_MI_SP
    .rept 32
    nop
    .endr
    jr    $t7
    move  $v0, $s5

    .balign 32
.Lk_4908_6:                         /* cycle::before_uncached_store visibility mask (d=1..4) */
    move  $t7, $ra
    ori   $s5, $zero, 0             /* result bitmask */
    ori   $s6, $zero, 1             /* d = 1..4 */
.L_ucst_loop:
    /* Line 0 = 0x8025_0200..0x8025_021F; Line 1 = 0x8025_0220..0x8025_023F
     * Place `sw $a1, 0($a0)` at 0x8025_0220 - 4*d, targeting 0xA025_0220! */
    lui   $t0, 0x8025
    ori   $t0, $t0, 0x0200
    /* Fill 0x8025_0200..+0x3C with NOPs */
    move  $t1, $t0
    ori   $t2, $zero, 16
1:  sw    $zero, 0($t1)
    addiu $t1, $t1, 4
    addiu $t2, $t2, -1
    bne   $t2, $zero, 1b
    nop
    /* Put `sw $a1, 0($a0)` at 0x8025_0220 - 4*d */
    addiu $t1, $t0, 0x20
    sll   $t2, $s6, 2
    subu  $t1, $t1, $t2
    lui   $t3, 0xAC85               /* sw $a1, 0($a0) */
    sw    $t3, 0($t1)
    /* At +0x20: initial `ori $v0, $zero, 0` (0x34020000), +0x24: jr $ra, +0x28: nop */
    lui   $t3, 0x3402
    sw    $t3, 0x20($t0)
    lui   $t3, 0x03E0
    ori   $t3, $t3, 0x0008          /* jr $ra */
    sw    $t3, 0x24($t0)
    sw    $zero, 0x28($t0)
    /* Writeback D-cache and invalidate BOTH I-lines (Line 0 & Line 1) */
    cache 0x19, 0x00($t0)
    cache 0x19, 0x10($t0)
    cache 0x19, 0x20($t0)
    cache 0x19, 0x30($t0)
    sync
    cache 0x10, 0x00($t0)
    cache 0x10, 0x20($t0)
    sync
    /* Call stub: $a0 = 0xA025_0220, $a1 = `ori $v0, $zero, 1` (0x34020001) */
    lui   $a0, 0xA025
    ori   $a0, $a0, 0x0220
    lui   $a1, 0x3402
    ori   $a1, $a1, 0x0001
    jalr  $ra, $t0
    nop
    beq   $v0, $zero, 2f
    nop
    addiu $t2, $s6, -1
    ori   $t3, $zero, 1
    sllv  $t3, $t3, $t2
    or    $s5, $s5, $t3
2:  addiu $s6, $s6, 1
    sltiu $t2, $s6, 5
    bne   $t2, $zero, .L_ucst_loop
    nop
    jr    $t7
    move  $v0, $s5

    .balign 32
.Lk_4908_7:                         /* cycle::before_cache self-invalidating I-line */
    move  $t7, $ra
    lui   $t0, 0x8025
    ori   $t0, $t0, 0x0400          /* 32B aligned */
    /* Build 1-line (32B) stub:
     * +0x00: beq   $a0, $zero, +16  (skip to +0x14 if warm-up) -> 0x10800004
     * +0x04: nop
     * +0x08: cache 0x10, 0($a1)     (Hit_Invalidate_I on self!) -> 0xBCB00000
     * +0x0C: ori   $v0, $zero, 0x11 -> 0x34020011
     * +0x10: ori   $v1, $zero, 0x11 -> 0x34030011
     * +0x14: jr    $ra              -> 0x03E00008
     * +0x18: nop
     */
    lui   $t1, 0x1080
    ori   $t1, $t1, 0x0004          /* beq $a0, $zero, +0x14 */
    sw    $t1, 0x00($t0)
    sw    $zero, 0x04($t0)
    lui   $t1, 0xBCB0               /* cache 0x10, 0($a1) */
    sw    $t1, 0x08($t0)
    lui   $t1, 0x3402
    ori   $t1, $t1, 0x0011          /* ori $v0, $zero, 0x11 */
    sw    $t1, 0x0C($t0)
    lui   $t1, 0x3403
    ori   $t1, $t1, 0x0011          /* ori $v1, $zero, 0x11 */
    sw    $t1, 0x10($t0)
    lui   $t1, 0x03E0
    ori   $t1, $t1, 0x0008          /* jr $ra */
    sw    $t1, 0x14($t0)
    sw    $zero, 0x18($t0)
    sw    $zero, 0x1C($t0)
    cache 0x19, 0x00($t0)
    cache 0x19, 0x10($t0)
    sync
    cache 0x10, 0x00($t0)
    sync
    /* Pass 1: warm the I-line with 0x11 opcodes ($a0 = 0) */
    ori   $a0, $zero, 0
    move  $a1, $t0
    jalr  $ra, $t0
    nop
    /* Overwrite +0x0C and +0x10 in backing RDRAM via KSEG1 with 0x22 opcodes */
    lui   $t2, 0xA025
    ori   $t2, $t2, 0x0400
    lui   $t1, 0x3402
    ori   $t1, $t1, 0x0022
    sw    $t1, 0x0C($t2)
    lui   $t1, 0x3403
    ori   $t1, $t1, 0x0022
    sw    $t1, 0x10($t2)
    .rept 16
    nop
    .endr
    /* Pass 2: execute self-invalidation ($a0 = 1) */
    ori   $a0, $zero, 1
    move  $a1, $t0
    jalr  $ra, $t0
    nop
    sll   $v0, $v0, 8
    jr    $t7
    or    $v0, $v0, $v1

probe_timing_cal_end:
