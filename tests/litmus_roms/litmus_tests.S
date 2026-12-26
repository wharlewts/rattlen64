/*
 * Handwritten MIPS III assembly kernels for C01-C10 Hardware Coherence &
 * VR4300i Silicon Litmus Suite (`rattlen64_litmus_c01_c10.z64`).
 *
 * Strictly `.set noreorder` + `.set noat` so the assembler/compiler cannot
 * reorder, coalesce, or elide a single `CACHE`, `LW`, `SW`, `LL`, `SC`,
 * `TLBWI`, `CTC1`, `ADD.S`, `MUL.S`, `DIV.S`, or delay-slot `SYSCALL`.
 *
 * Calling convention (o32):
 *   void litmus_cXX(LitmusTestResult *out);   // $a0 = out
 *
 * LitmusTestResult layout (10 x u32 = 40 bytes):
 *   0($a0)  test_id (1..10)
 *   4($a0)  passed  (1 = PASS, 0 = FAIL)
 *   8($a0)  obs[0]
 *  12($a0)  obs[1]
 *  16($a0)  obs[2]
 *  20($a0)  obs[3]
 *  24($a0)  obs[4]
 *  28($a0)  obs[5]
 *  32($a0)  obs[6]
 *  36($a0)  obs[7]
 *
 * Target physical line (representative D-cache line):
 *   phys  = 0x0024_D240 (D-cache index 292 = 0x124, tag 0x0024D)
 *   KSEG0 = 0x8024_D240
 *   KSEG1 = 0xA024_D240
 *   Alias (+8 KiB, same D-cache index 292, tag 0x0024F):
 *     KSEG0 = 0x8024_F240
 *     KSEG1 = 0xA024_F240
 *
 * Fixed ROM PI DMA sentinel (16 bytes at ROM offset 0x8000 -> PI 0x1000_8000):
 *   [0xCAFEBABE, 0x1337C0DE, 0x0BADF00D, 0xFACEB00C]
 *
 * Uncached exception diagnostic struct at 0xA03F_E800:
 *   +0x00 exc_count
 *   +0x04 last_cause
 *   +0x08 last_epc
 *   +0x0C last_fcsr
 */
    .section .text
    .set noreorder
    .set noat

    .globl litmus_exc_handler
    .globl litmus_emux_detect
    .globl litmus_read_prid
    .globl litmus_read_fcr0
    .globl litmus_read_count
    .globl litmus_c01
    .globl litmus_c02
    .globl litmus_c03
    .globl litmus_c04
    .globl litmus_c05
    .globl litmus_c06
    .globl litmus_c07
    .globl litmus_c08
    .globl litmus_c09
    .globl litmus_c10

/* =========================================================================
 * General Exception Handler (uses ONLY $k0/$k1 and uncached 0xA03F_E800)
 * ========================================================================= */
    .balign 16
litmus_exc_handler:
    lui   $k1, 0xA03F
    ori   $k1, $k1, 0xE800          /* EXC_DIAG = 0xA03F_E800 */
    lw    $k0, 0($k1)
    addiu $k0, $k0, 1
    sw    $k0, 0($k1)               /* exc_count++ */
    mfc0  $k0, $13                  /* Cause */
    sw    $k0, 4($k1)               /* last_cause */
    mfc0  $k0, $14                  /* EPC */
    sw    $k0, 8($k1)               /* last_epc */

    mfc0  $k0, $13                  /* extract ExcCode = (Cause >> 2) & 0x1F */
    srl   $k0, $k0, 2
    andi  $k0, $k0, 0x1F

    ori   $k1, $zero, 15            /* ExcCode::FloatingPoint */
    beq   $k0, $k1, .Lexc_fpe
    nop
    ori   $k1, $zero, 8             /* ExcCode::Syscall */
    beq   $k0, $k1, .Lexc_syscall
    nop

    /* Fallback: advance EPC += 4 */
    mfc0  $k0, $14
    addiu $k0, $k0, 4
    mtc0  $k0, $14
    nop
    nop
    nop
    eret
    nop

.Lexc_fpe:
    cfc1  $k0, $31                  /* FCSR */
    lui   $k1, 0xA03F
    ori   $k1, $k1, 0xE800
    sw    $k0, 12($k1)              /* last_fcsr */
    /* Clear FCSR Cause bits [17:12] (0x0003_F000) so FPE does not re-fire */
    lui   $k1, 0xFFFC
    ori   $k1, $k1, 0x0FFF
    and   $k0, $k0, $k1
    ctc1  $k0, $31
    mfc0  $k0, $14
    addiu $k0, $k0, 4
    mtc0  $k0, $14
    nop
    nop
    nop
    eret
    nop

.Lexc_syscall:
    mfc0  $k0, $13                  /* Cause.BD is bit 31 (sign bit) */
    mfc0  $k1, $14                  /* EPC */
    bltz  $k0, .Lexc_sys_bd
    addiu $k1, $k1, 4               /* non-BD: EPC + 4 */
    j     .Lexc_sys_ret
    nop
.Lexc_sys_bd:
    addiu $k1, $k1, 4               /* BD: EPC + 8 total -> skips branch + delay slot */
.Lexc_sys_ret:
    mtc0  $k1, $14
    nop
    nop
    nop
    eret
    nop

/* =========================================================================
 * Helper CSR / EMUX probes
 * ========================================================================= */
litmus_emux_detect:
    addiu $t0, $zero, 0             /* $8 = 0 */
    .word 0x42800060                /* EMUX XDETECT ($8 = caps; inert no-op on VR4300i) */
    jr    $ra
    move  $v0, $t0

litmus_read_prid:
    mfc0  $v0, $15                  /* COP0 PRId */
    jr    $ra
    nop

litmus_read_fcr0:
    cfc1  $v0, $0                   /* COP1 FCR0 */
    jr    $ra
    nop

litmus_read_count:
    mfc0  $v0, $9                   /* COP0 Count */
    jr    $ra
    nop

/* =========================================================================
 * C01: Stale D-cache vs KSEG1 uncached write
 *   Write 0x93579BDF via KSEG0 (0x8024D240, cached dirty),
 *   Write 0x92579BDF via KSEG1 (0xA024D240, bypasses D-cache),
 *   Read KSEG0 -> must still return 0x93579BDF; KSEG1 -> 0x92579BDF.
 *   NOTE: Leaves line 0x8024D240 dirty for C02!
 *   obs[0] = k0_val (exp 0x93579BDF), obs[1] = k1_val (exp 0x92579BDF)
 * ========================================================================= */
litmus_c01:
    ori   $t9, $zero, 1
    sw    $t9, 0($a0)               /* test_id = 1 */

    lui   $t0, 0x8024
    ori   $t0, $t0, 0xD240          /* KSEG0 target */
    lui   $t1, 0xA024
    ori   $t1, $t1, 0xD240          /* KSEG1 target */

    /* Start from clean invalidated line */
    cache 0x11, 0($t0)              /* Hit_Invalidate_D */
    sw    $zero, 0($t1)             /* RDRAM = 0 */

    lui   $t2, 0x9357
    ori   $t2, $t2, 0x9BDF          /* 0x93579BDF */
    lui   $t3, 0x9257
    ori   $t3, $t3, 0x9BDF          /* 0x92579BDF */

    sw    $t2, 0($t0)               /* KSEG0 store -> dirty D-cache */
    sw    $t3, 0($t1)               /* KSEG1 store -> bypasses D-cache to RDRAM */

    lw    $t4, 0($t0)               /* KSEG0 read (expect stale 0x93579BDF) */
    lw    $t5, 0($t1)               /* KSEG1 read (expect RDRAM 0x92579BDF) */

    sw    $t4, 8($a0)               /* obs[0] = k0_val */
    sw    $t5, 12($a0)              /* obs[1] = k1_val */

    ori   $t8, $zero, 0
    bne   $t4, $t2, .Lc01_done
    nop
    bne   $t5, $t3, .Lc01_done
    nop
    ori   $t8, $zero, 1
.Lc01_done:
    sw    $t8, 4($a0)               /* passed */
    jr    $ra
    nop

/* =========================================================================
 * C02: Hit_Writeback_D (CACHE 0x19) clobbers uncached KSEG1 update
 *   Continuing directly from C01 (line 0x8024D240 is dirty with 0x93579BDF,
 *   backing RDRAM holds 0x92579BDF):
 *   Execute CACHE 0x19 on 0x8024D240 -> KSEG1 read must now return 0x93579BDF.
 *   obs[0] = k1_after_wb (exp 0x93579BDF), obs[1] = k0_after_wb (exp 0x93579BDF)
 * ========================================================================= */
litmus_c02:
    ori   $t9, $zero, 2
    sw    $t9, 0($a0)               /* test_id = 2 */

    lui   $t0, 0x8024
    ori   $t0, $t0, 0xD240
    lui   $t1, 0xA024
    ori   $t1, $t1, 0xD240
    lui   $t2, 0x9357
    ori   $t2, $t2, 0x9BDF

    cache 0x19, 0($t0)              /* Hit_Writeback_D -> flushes 0x93579BDF to RDRAM */

    lw    $t4, 0($t1)               /* KSEG1 read (expect 0x93579BDF) */
    lw    $t5, 0($t0)               /* KSEG0 read (expect 0x93579BDF) */

    sw    $t4, 8($a0)               /* obs[0] = k1_after_wb */
    sw    $t5, 12($a0)              /* obs[1] = k0_after_wb */

    ori   $t8, $zero, 0
    bne   $t4, $t2, .Lc02_done
    nop
    bne   $t5, $t2, .Lc02_done
    nop
    ori   $t8, $zero, 1
.Lc02_done:
    sw    $t8, 4($a0)
    jr    $ra
    nop

/* =========================================================================
 * C03: Hit_Invalidate_D (CACHE 0x11) drops dirty D-cache line
 *   Continuing from C02 (RDRAM holds 0x93579BDF):
 *   Dirty 0x8024D240 via KSEG0 with 0xDEADBEEF,
 *   Execute CACHE 0x11 (Hit_Invalidate_D),
 *   Read KSEG0 -> must reload 0x93579BDF from RDRAM, NOT 0xDEADBEEF.
 *   obs[0] = k0_reload (exp 0x93579BDF), obs[1] = k1_val (exp 0x93579BDF)
 * ========================================================================= */
litmus_c03:
    ori   $t9, $zero, 3
    sw    $t9, 0($a0)               /* test_id = 3 */

    lui   $t0, 0x8024
    ori   $t0, $t0, 0xD240
    lui   $t1, 0xA024
    ori   $t1, $t1, 0xD240
    lui   $t2, 0x9357
    ori   $t2, $t2, 0x9BDF
    lui   $t3, 0xDEAD
    ori   $t3, $t3, 0xBEEF

    sw    $t3, 0($t0)               /* Dirty D-cache with 0xDEADBEEF */
    cache 0x11, 0($t0)              /* Hit_Invalidate_D -> drops dirty line */

    lw    $t4, 0($t0)               /* KSEG0 reload from RDRAM (expect 0x93579BDF) */
    lw    $t5, 0($t1)               /* KSEG1 read (expect 0x93579BDF) */

    sw    $t4, 8($a0)               /* obs[0] */
    sw    $t5, 12($a0)              /* obs[1] */

    ori   $t8, $zero, 0
    bne   $t4, $t2, .Lc03_done
    nop
    bne   $t5, $t2, .Lc03_done
    nop
    ori   $t8, $zero, 1
.Lc03_done:
    sw    $t8, 4($a0)
    jr    $ra
    nop

/* =========================================================================
 * C04: Create_Dirty_Exclusive_D (CACHE 0x0D) — no silent RDRAM merge
 *   1. Seed backing RDRAM at 0xA024D240..+12 with 0xAAAA0000..0xAAAA000C
 *   2. Seed same-index (292) line 0xA024F240..+12 with 0x55550000, 0x66660004,
 *      0x77770008, 0x8888000C and read 0x8024F240 to populate D-cache slot 292
 *      deterministically with those bytes (tag 0x0024F, clean).
 *   3. Execute CACHE 0x0D on 0x8024D240 (allocates tag 0x0024D WITHOUT reading
 *      RDRAM!), store 0x11223344 at +0, then CACHE 0x19 (Hit_Writeback_D).
 *   4. Read KSEG1 0xA024D240..+12:
 *      w0 == 0x11223344 AND w1 != 0xAAAA0004 AND w2 != 0xAAAA0008 AND w3 != 0xAAAA000C.
 *      (On VR4300i silicon & rattlen64, w1..w3 equal prior slot-292 contents
 *      0x66660004, 0x77770008, 0x8888000C!)
 *   obs[0..3] = w0..w3 from KSEG1 0xA024D240..+12
 * ========================================================================= */
litmus_c04:
    ori   $t9, $zero, 4
    sw    $t9, 0($a0)               /* test_id = 4 */

    lui   $t0, 0x8024
    ori   $t0, $t0, 0xD240          /* KSEG0 A (index 292, tag 0x0024D) */
    lui   $t1, 0xA024
    ori   $t1, $t1, 0xD240          /* KSEG1 A */
    lui   $t2, 0x8024
    ori   $t2, $t2, 0xF240          /* KSEG0 B (index 292, tag 0x0024F) */
    lui   $t3, 0xA024
    ori   $t3, $t3, 0xF240          /* KSEG1 B */

    /* Invalidate both tags */
    cache 0x11, 0($t0)
    cache 0x11, 0($t2)

    /* Seed backing RDRAM A with 0xAAAA0000..0xAAAA000C */
    lui   $t4, 0xAAAA
    ori   $t5, $t4, 0x0000
    sw    $t5, 0($t1)
    ori   $t5, $t4, 0x0004
    sw    $t5, 4($t1)
    ori   $t5, $t4, 0x0008
    sw    $t5, 8($t1)
    ori   $t5, $t4, 0x000C
    sw    $t5, 12($t1)

    /* Seed backing RDRAM B with deterministic pattern & fill slot 292 via KSEG0 B */
    lui   $t5, 0x5555
    sw    $t5, 0($t3)
    lui   $t5, 0x6666
    ori   $t5, $t5, 0x0004
    sw    $t5, 4($t3)
    lui   $t5, 0x7777
    ori   $t5, $t5, 0x0008
    sw    $t5, 8($t3)
    lui   $t5, 0x8888
    ori   $t5, $t5, 0x000C
    sw    $t5, 12($t3)
    lw    $zero, 0($t2)             /* Fill D-cache slot 292 with B (clean) */

    /* Create_Dirty_Exclusive_D on A (NO RDRAM fill!), store +0, writeback */
    cache 0x0D, 0($t0)
    lui   $t6, 0x1122
    ori   $t6, $t6, 0x3344
    sw    $t6, 0($t0)
    cache 0x19, 0($t0)              /* Hit_Writeback_D */

    /* Observe all 4 words in backing RDRAM A via KSEG1 */
    lw    $t4, 0($t1)               /* w0 */
    lw    $t5, 4($t1)               /* w1 */
    lw    $t7, 8($t1)               /* w2 */
    lw    $t9, 12($t1)              /* w3 */

    sw    $t4, 8($a0)               /* obs[0] = w0 */
    sw    $t5, 12($a0)              /* obs[1] = w1 */
    sw    $t7, 16($a0)              /* obs[2] = w2 */
    sw    $t9, 20($a0)              /* obs[3] = w3 */

    ori   $t8, $zero, 0
    bne   $t4, $t6, .Lc04_done      /* w0 must equal 0x11223344 */
    nop
    lui   $t6, 0xAAAA
    ori   $t6, $t6, 0x0004
    beq   $t5, $t6, .Lc04_done      /* w1 must NOT equal old RDRAM 0xAAAA0004 */
    nop
    lui   $t6, 0xAAAA
    ori   $t6, $t6, 0x0008
    beq   $t7, $t6, .Lc04_done      /* w2 must NOT equal old RDRAM 0xAAAA0008 */
    nop
    lui   $t6, 0xAAAA
    ori   $t6, $t6, 0x000C
    beq   $t9, $t6, .Lc04_done      /* w3 must NOT equal old RDRAM 0xAAAA000C */
    nop
    ori   $t8, $zero, 1
.Lc04_done:
    sw    $t8, 4($a0)
    jr    $ra
    nop

/* =========================================================================
 * C05: Same-index D-cache eviction (index 292 = 0x124, +8 KiB alias)
 *   Dirty 0x8024D240 with 0x93579BDF (RDRAM initially 0x22223333),
 *   Read conflicting KSEG0 0x8024F240 (RDRAM = 0x44445555) ->
 *   Automatic conflict eviction MUST write back 0x93579BDF to RDRAM 0x0024D240!
 *   obs[0] = pre_k1 (exp 0x22223333), obs[1] = post_k1 (exp 0x93579BDF),
 *   obs[2] = read_b (exp 0x44445555)
 * ========================================================================= */
litmus_c05:
    ori   $t9, $zero, 5
    sw    $t9, 0($a0)               /* test_id = 5 */

    lui   $t0, 0x8024
    ori   $t0, $t0, 0xD240          /* KSEG0 A */
    lui   $t1, 0xA024
    ori   $t1, $t1, 0xD240          /* KSEG1 A */
    lui   $t2, 0x8024
    ori   $t2, $t2, 0xF240          /* KSEG0 B (+8 KiB, same index 292) */
    lui   $t3, 0xA024
    ori   $t3, $t3, 0xF240          /* KSEG1 B */

    cache 0x11, 0($t0)
    cache 0x11, 0($t2)

    lui   $t4, 0x2222
    ori   $t4, $t4, 0x3333
    sw    $t4, 0($t1)               /* RDRAM A = 0x22223333 */
    lui   $t5, 0x4444
    ori   $t5, $t5, 0x5555
    sw    $t5, 0($t3)               /* RDRAM B = 0x44445555 */

    lui   $t6, 0x9357
    ori   $t6, $t6, 0x9BDF
    sw    $t6, 0($t0)               /* Dirty A in D-cache index 292 */

    lw    $t7, 0($t1)               /* pre_k1 (expect 0x22223333) */
    lw    $t9, 0($t2)               /* Conflict miss on B -> evicts dirty A! */
    lw    $v1, 0($t1)               /* post_k1 (expect 0x93579BDF) */

    sw    $t7, 8($a0)               /* obs[0] = pre_k1 */
    sw    $v1, 12($a0)              /* obs[1] = post_k1 */
    sw    $t9, 16($a0)              /* obs[2] = read_b */

    ori   $t8, $zero, 0
    bne   $t7, $t4, .Lc05_done
    nop
    bne   $v1, $t6, .Lc05_done
    nop
    bne   $t9, $t5, .Lc05_done
    nop
    ori   $t8, $zero, 1
.Lc05_done:
    sw    $t8, 4($a0)
    jr    $ra
    nop

/* =========================================================================
 * C06: Non-coherent PI DMA vs dirty D-cache line
 *   1. Dirty 0x8024D240 via KSEG0 with 0x93579BDF
 *   2. Issue PI DMA (Cart ROM 0x1000_8000 -> RDRAM 0x0024_D240, 16 B) WITHOUT
 *      Hit_Invalidate_D!
 *   3. Verify KSEG0 still reads stale 0x93579BDF while KSEG1 reads DMA'd
 *      sentinel 0xCAFEBABE.
 *   4. Execute CACHE 0x19 (Hit_Writeback_D) -> verify KSEG1 is now clobbered
 *      back to 0x93579BDF!
 *   obs[0] = k0_stale (0x93579BDF), obs[1] = k1_dma (0xCAFEBABE),
 *   obs[2] = k1_clob  (0x93579BDF)
 * ========================================================================= */
litmus_c06:
    ori   $t9, $zero, 6
    sw    $t9, 0($a0)               /* test_id = 6 */

    lui   $t0, 0x8024
    ori   $t0, $t0, 0xD240
    lui   $t1, 0xA024
    ori   $t1, $t1, 0xD240

    cache 0x11, 0($t0)
    sw    $zero, 0($t1)

    lui   $t2, 0x9357
    ori   $t2, $t2, 0x9BDF
    sw    $t2, 0($t0)               /* Dirty D-cache line */

    /* PI DMA: 0x1000_8000 -> 0x0024_D240, 16 bytes (PI_WR_LEN = 15) */
    lui   $t3, 0xA460
.Lc06_pi_pre:
    lw    $t4, 0x0010($t3)
    andi  $t4, $t4, 0x03
    bne   $t4, $zero, .Lc06_pi_pre
    nop

    lui   $t4, 0x0024
    ori   $t4, $t4, 0xD240
    sw    $t4, 0x0000($t3)          /* PI_DRAM_ADDR = 0x0024_D240 */
    lui   $t4, 0x1000
    ori   $t4, $t4, 0x8000
    sw    $t4, 0x0004($t3)          /* PI_CART_ADDR = 0x1000_8000 */
    ori   $t4, $zero, 15
    sw    $t4, 0x000C($t3)          /* PI_WR_LEN = 15 (16 bytes) */

.Lc06_pi_post:
    lw    $t4, 0x0010($t3)
    andi  $t4, $t4, 0x03
    bne   $t4, $zero, .Lc06_pi_post
    nop
    ori   $t4, $zero, 2
    sw    $t4, 0x0010($t3)          /* Clear PI IRQ */

    lw    $t5, 0($t0)               /* KSEG0 stale read (expect 0x93579BDF) */
    lw    $t6, 0($t1)               /* KSEG1 DMA read (expect 0xCAFEBABE) */

    cache 0x19, 0($t0)              /* Hit_Writeback_D -> clobbers DMA'd bytes! */
    lw    $t7, 0($t1)               /* KSEG1 post-clobber (expect 0x93579BDF) */

    sw    $t5, 8($a0)               /* obs[0] = k0_stale */
    sw    $t6, 12($a0)              /* obs[1] = k1_dma */
    sw    $t7, 16($a0)              /* obs[2] = k1_clob */

    lui   $t9, 0xCAFE
    ori   $t9, $t9, 0xBABE
    ori   $t8, $zero, 0
    bne   $t5, $t2, .Lc06_done
    nop
    bne   $t6, $t9, .Lc06_done
    nop
    bne   $t7, $t2, .Lc06_done
    nop
    ori   $t8, $zero, 1
.Lc06_done:
    sw    $t8, 4($a0)
    jr    $ra
    nop

/* =========================================================================
 * C07: Bracketed PI DMA with Hit_Invalidate_D
 *   Dirty 0x8024D240 with 0xDEADC0DE, bracket PI DMA (0x1000_8000 ->
 *   0x0024_D240, 16 B) with Hit_Invalidate_D before & after, verify all 4 words
 *   agree bit-for-bit across KSEG0 and KSEG1 and match ROM sentinel.
 *   obs[0..3] = k0[0..3], obs[4..7] = k1[0..3]
 * ========================================================================= */
litmus_c07:
    ori   $t9, $zero, 7
    sw    $t9, 0($a0)               /* test_id = 7 */

    lui   $t0, 0x8024
    ori   $t0, $t0, 0xD240
    lui   $t1, 0xA024
    ori   $t1, $t1, 0xD240

    /* Dirty line first */
    lui   $t2, 0xDEAD
    ori   $t2, $t2, 0xC0DE
    sw    $t2, 0($t0)

    /* Pre-DMA Hit_Invalidate_D */
    cache 0x11, 0($t0)

    /* PI DMA: 0x1000_8000 -> 0x0024_D240, 16 bytes */
    lui   $t3, 0xA460
.Lc07_pi_pre:
    lw    $t4, 0x0010($t3)
    andi  $t4, $t4, 0x03
    bne   $t4, $zero, .Lc07_pi_pre
    nop

    lui   $t4, 0x0024
    ori   $t4, $t4, 0xD240
    sw    $t4, 0x0000($t3)
    lui   $t4, 0x1000
    ori   $t4, $t4, 0x8000
    sw    $t4, 0x0004($t3)
    ori   $t4, $zero, 15
    sw    $t4, 0x000C($t3)

.Lc07_pi_post:
    lw    $t4, 0x0010($t3)
    andi  $t4, $t4, 0x03
    bne   $t4, $zero, .Lc07_pi_post
    nop
    ori   $t4, $zero, 2
    sw    $t4, 0x0010($t3)

    /* Post-DMA Hit_Invalidate_D */
    cache 0x11, 0($t0)

    /* Read all 4 words from KSEG0 & KSEG1 */
    lw    $t4, 0($t0)
    lw    $t5, 4($t0)
    lw    $t6, 8($t0)
    lw    $t7, 12($t0)
    sw    $t4, 8($a0)               /* obs[0..3] = k0[0..3] */
    sw    $t5, 12($a0)
    sw    $t6, 16($a0)
    sw    $t7, 20($a0)

    lw    $v0, 0($t1)
    lw    $v1, 4($t1)
    sw    $v0, 24($a0)              /* obs[4] = k1[0] */
    sw    $v1, 28($a0)              /* obs[5] = k1[1] */
    lw    $t2, 8($t1)
    lw    $t3, 12($t1)
    sw    $t2, 32($a0)              /* obs[6] = k1[2] */
    sw    $t3, 36($a0)              /* obs[7] = k1[3] */

    ori   $t8, $zero, 0
    bne   $t4, $v0, .Lc07_done
    nop
    bne   $t5, $v1, .Lc07_done
    nop
    bne   $t6, $t2, .Lc07_done
    nop
    bne   $t7, $t3, .Lc07_done
    nop

    /* Verify exact ROM sentinel constants */
    lui   $t9, 0xCAFE
    ori   $t9, $t9, 0xBABE
    bne   $t4, $t9, .Lc07_done
    nop
    lui   $t9, 0x1337
    ori   $t9, $t9, 0xC0DE
    bne   $t5, $t9, .Lc07_done
    nop
    lui   $t9, 0x0BAD
    ori   $t9, $t9, 0xF00D
    bne   $t6, $t9, .Lc07_done
    nop
    lui   $t9, 0xFACE
    ori   $t9, $t9, 0xB00C
    bne   $t7, $t9, .Lc07_done
    nop
    ori   $t8, $zero, 1
.Lc07_done:
    sw    $t8, 4($a0)
    jr    $ra
    nop

/* =========================================================================
 * C08: VR4300i FCSR Flush-To-Zero + Subnormal Input Trap + Canonical MIPS QNaN
 *   Tests with FCSR = 0x0100_0000 (FS=1, RM=RN, Enables=0) AND
 *   FCSR = 0x0100_0800 (FPCSR_FS | FPCSR_EV):
 *   1. 1e-30f * 1e-15f (0x0DA24260 * 0x26901D7D) underflow -> exact +0.0f (0x00000000)
 *   2. 1e-20f * 1e-20f (0x1E3CE508 * 0x1E3CE508) underflow -> exact +0.0f (0x00000000)
 *   3. 0.0f / 0.0f with FCSR = 0x0100_0000 -> canonical MIPS QNaN 0x7FBF_FFFF
 *   4. 1.4e-45f + 0.0f (0x00000001 + 0x00000000) with FCSR = 0x0100_0000 ->
 *      On real VR4300i silicon (Manual §7.4.6), subnormal INPUT raises FPE
 *      (ExcCode=15, FCSR.Cause.E=1 = 0x0002_0000) even when FS=1!
 *   5. 0.0f / 0.0f with FCSR = 0x0100_0800 (FS | EV) -> raises FPE
 *      (ExcCode=15, FCSR.Cause.V=1 = 0x0001_0000).
 *
 *   obs[0] = mul1_res   (1e-30 * 1e-15, exp 0x00000000)
 *   obs[1] = mul2_res   (1e-20 * 1e-20, exp 0x00000000)
 *   obs[2] = qnan_res   (0.0 / 0.0,     exp 0x7FBFFFFF)
 *   obs[3] = add_exc_cnt (delta exc count on 1.4e-45 + 0.0, exp 1 on VR4300i)
 *   obs[4] = add_fcsr   (FCSR captured in FPE handler, bit 17 E=1)
 *   obs[5] = add_fd     (fd after 1.4e-45 + 0.0; untouched sentinel 0x5A5A5A5A on trap)
 *   obs[6] = ev_exc_cnt (delta exc count on 0.0/0.0 under FS|EV, exp 1)
 *   obs[7] = ev_fcsr    (FCSR captured under FS|EV, bit 16 V=1)
 * ========================================================================= */
litmus_c08:
    addiu $sp, $sp, -16
    sw    $s0, 0($sp)
    sw    $s1, 4($sp)
    sw    $s2, 8($sp)
    sw    $s3, 12($sp)

    ori   $t9, $zero, 8
    sw    $t9, 0($a0)               /* test_id = 8 */

    lui   $t0, 0xA03F
    ori   $t0, $t0, 0xE800          /* EXC_DIAG */

    /* Set FCSR = 0x0100_0000 (FS = 1, Enables = 0, RM = RN) */
    lui   $t1, 0x0100
    ctc1  $t1, $31
    nop
    nop

    /* 8a: 1e-30f (0x0DA24260) * 1e-15f (0x26901D7D) -> +0.0f (0x00000000) */
    lui   $t2, 0x0DA2
    ori   $t2, $t2, 0x4260
    mtc1  $t2, $f2
    lui   $t3, 0x2690
    ori   $t3, $t3, 0x1D7D
    mtc1  $t3, $f4
    lui   $t4, 0x5A5A
    ori   $t4, $t4, 0x5A5A
    mtc1  $t4, $f6                  /* pre-fill fd with sentinel */
    nop
    mul.s $f6, $f2, $f4
    mfc1  $t5, $f6
    sw    $t5, 8($a0)               /* obs[0] = mul1_res */

    /* 8b: 1e-20f (0x1E3CE508) * 1e-20f -> +0.0f (0x00000000) */
    lui   $t2, 0x1E3C
    ori   $t2, $t2, 0xE508
    mtc1  $t2, $f2
    mtc1  $t4, $f6
    nop
    mul.s $f6, $f2, $f2
    mfc1  $t6, $f6
    sw    $t6, 12($a0)              /* obs[1] = mul2_res */

    /* 8c: 0.0f / 0.0f with FCSR = 0x0100_0000 -> canonical MIPS QNaN 0x7FBF_FFFF */
    ctc1  $t1, $31                  /* reset FCSR = 0x0100_0000 */
    mtc1  $zero, $f2
    mtc1  $zero, $f4
    mtc1  $t4, $f6
    nop
    div.s $f6, $f2, $f4
    mfc1  $t7, $f6
    sw    $t7, 16($a0)              /* obs[2] = qnan_res */

    /* 8d: 1.4e-45f (0x00000001) + 0.0f with FCSR = 0x0100_0000 (VR4300i traps E=1!) */
    ctc1  $t1, $31                  /* FCSR = 0x0100_0000 */
    lw    $s0, 0($t0)               /* exc_count before */
    sw    $zero, 12($t0)            /* clear last_fcsr */
    ori   $t2, $zero, 1             /* 0x00000001 = 1.4e-45f (subnormal) */
    mtc1  $t2, $f2
    mtc1  $zero, $f4                /* 0.0f */
    mtc1  $t4, $f6                  /* sentinel 0x5A5A5A5A */
    nop
    add.s $f6, $f2, $f4
    nop
    lw    $s1, 0($t0)               /* exc_count after */
    subu  $s1, $s1, $s0             /* add_exc_cnt */
    lw    $s2, 12($t0)              /* add_fcsr */
    mfc1  $s3, $f6                  /* add_fd */
    sw    $s1, 20($a0)              /* obs[3] = add_exc_cnt */
    sw    $s2, 24($a0)              /* obs[4] = add_fcsr */
    sw    $s3, 28($a0)              /* obs[5] = add_fd */

    /* 8e: FCSR = FPCSR_FS | FPCSR_EV (0x0100_0800): 0.0f / 0.0f traps V=1! */
    lui   $t1, 0x0100
    ori   $t1, $t1, 0x0800          /* FS | EV */
    ctc1  $t1, $31
    lw    $s0, 0($t0)
    sw    $zero, 12($t0)
    mtc1  $zero, $f2
    mtc1  $zero, $f4
    nop
    div.s $f6, $f2, $f4
    nop
    lw    $v0, 0($t0)
    subu  $v0, $v0, $s0             /* ev_exc_cnt */
    lw    $v1, 12($t0)              /* ev_fcsr */
    sw    $v0, 32($a0)              /* obs[6] = ev_exc_cnt */
    sw    $v1, 36($a0)              /* obs[7] = ev_fcsr */

    /* Restore clean FCSR = 0x0100_0000 */
    lui   $t1, 0x0100
    ctc1  $t1, $31

    /* Evaluate PASS:
     *   mul1_res == 0 && mul2_res == 0 && qnan_res == 0x7FBFFFFF &&
     *   add_exc_cnt == 1 && (add_fcsr & 0x00020000) != 0 &&
     *   ev_exc_cnt == 1 && (ev_fcsr & 0x00010000) != 0 */
    ori   $t8, $zero, 0
    bne   $t5, $zero, .Lc08_done
    nop
    bne   $t6, $zero, .Lc08_done
    nop
    lui   $t9, 0x7FBF
    ori   $t9, $t9, 0xFFFF
    bne   $t7, $t9, .Lc08_done
    nop
    ori   $t9, $zero, 1
    bne   $s1, $t9, .Lc08_done
    nop
    lui   $t9, 0x0002
    and   $t9, $s2, $t9
    beq   $t9, $zero, .Lc08_done
    nop
    ori   $t9, $zero, 1
    bne   $v0, $t9, .Lc08_done
    nop
    lui   $t9, 0x0001
    and   $t9, $v1, $t9
    beq   $t9, $zero, .Lc08_done
    nop
    ori   $t8, $zero, 1
.Lc08_done:
    sw    $t8, 4($a0)
    lw    $s0, 0($sp)
    lw    $s1, 4($sp)
    lw    $s2, 8($sp)
    lw    $s3, 12($sp)
    jr    $ra
    addiu $sp, $sp, 16

/* =========================================================================
 * C09: TLB 4 KiB remap aliasing 0x0024D240 + VR4300i VIPT cache-color synonym
 *   Program TLB entry 0 via TLBWI:
 *     PageMask = 0x0000_0000 (4 KiB)
 *     EntryHi  = 0x0010_0000 (KUSEG VPN2 for 0x0010_0000..0x0010_1FFF)
 *     EntryLo0 = 0x0000_935F (PFN=0x0024D, C=3 cached, D=1, V=1, G=1)
 *     EntryLo1 = 0x0000_0001 (V=0, G=1 -> Entry is Global)
 *   1. Write 0x92579BDF via KUSEG 0x0010_0240 (maps to phys 0x0024_D240,
 *      D-cache virtual index 0x024 = 36!).
 *   2. Before writeback: KSEG1 0xA024_D240 still sees 0x11112222, AND KSEG0
 *      0x8024_D240 (virtual index 0x124 = 292 != 36!) also sees 0x11112222.
 *   3. Execute Hit_Writeback_Invalidate_D (0x15) on 0x0010_0240 and
 *      Hit_Invalidate_D (0x11) on 0x8024_D240.
 *   4. After writeback+inval: BOTH KSEG1 0xA024_D240 and KSEG0 0x8024_D240
 *      read 0x92579BDF!
 *   5. Unmap TLB entry 0 cleanly.
 *   obs[0] = k1_before (0x11112222), obs[1] = k0_before (0x11112222),
 *   obs[2] = k1_after  (0x92579BDF), obs[3] = k0_after  (0x92579BDF)
 * ========================================================================= */
litmus_c09:
    ori   $t9, $zero, 9
    sw    $t9, 0($a0)               /* test_id = 9 */

    lui   $t0, 0x8024
    ori   $t0, $t0, 0xD240          /* KSEG0 (index 0x124) */
    lui   $t1, 0xA024
    ori   $t1, $t1, 0xD240          /* KSEG1 */
    lui   $t2, 0x0010
    ori   $t2, $t2, 0x0240          /* KUSEG TLB alias (index 0x024) */

    /* Clear both indices (0x124 and 0x024) and seed RDRAM = 0x11112222 */
    cache 0x11, 0($t0)              /* Hit_Invalidate_D 0x8024D240 */
    lui   $t3, 0x8000
    ori   $t3, $t3, 0x0240
    cache 0x01, 0($t3)              /* Index_WB_Invalidate_D index 0x024 */

    lui   $t3, 0x1111
    ori   $t3, $t3, 0x2222
    sw    $t3, 0($t1)               /* RDRAM = 0x11112222 */

    /* Program TLB entry 0 via TLBWI */
    mtc0  $zero, $0                 /* Index = 0 */
    mtc0  $zero, $5                 /* PageMask = 0 (4 KiB) */
    lui   $t4, 0x0010
    mtc0  $t4, $10                  /* EntryHi = 0x0010_0000 */
    ori   $t4, $zero, 0x935F        /* PFN=0x0024D (<<6 = 0x9340) | C=3 | D=1 | V=1 | G=1 */
    mtc0  $t4, $2                   /* EntryLo0 = 0x0000_935F */
    ori   $t4, $zero, 0x0001        /* V=0, G=1 */
    mtc0  $t4, $3                   /* EntryLo1 = 0x0000_0001 */
    nop
    nop
    tlbwi
    nop
    nop
    nop
    nop

    /* Write 0x92579BDF through TLB-mapped KUSEG 0x0010_0240 */
    lui   $t4, 0x9257
    ori   $t4, $t4, 0x9BDF
    sw    $t4, 0($t2)

    /* Observe KSEG1 and KSEG0 BEFORE writeback (VIPT synonym) */
    lw    $t5, 0($t1)               /* k1_before (expect 0x11112222) */
    lw    $t6, 0($t0)               /* k0_before (expect 0x11112222) */

    /* Flush TLB VA line & invalidate KSEG0 synonym line */
    cache 0x15, 0($t2)              /* Hit_Writeback_Invalidate_D on 0x0010_0240 */
    cache 0x11, 0($t0)              /* Hit_Invalidate_D on 0x8024_D240 */

    /* Observe KSEG1 and KSEG0 AFTER sync */
    lw    $t7, 0($t1)               /* k1_after (expect 0x92579BDF) */
    lw    $t9, 0($t0)               /* k0_after (expect 0x92579BDF) */

    /* Unmap TLB entry 0 cleanly */
    mtc0  $zero, $0
    lui   $v0, 0x8000
    mtc0  $v0, $10
    mtc0  $zero, $2
    mtc0  $zero, $3
    nop
    nop
    tlbwi
    nop
    nop

    sw    $t5, 8($a0)               /* obs[0] = k1_before */
    sw    $t6, 12($a0)              /* obs[1] = k0_before */
    sw    $t7, 16($a0)              /* obs[2] = k1_after */
    sw    $t9, 20($a0)              /* obs[3] = k0_after */

    ori   $t8, $zero, 0
    bne   $t5, $t3, .Lc09_done
    nop
    bne   $t6, $t3, .Lc09_done
    nop
    bne   $t7, $t4, .Lc09_done
    nop
    bne   $t9, $t4, .Lc09_done
    nop
    ori   $t8, $zero, 1
.Lc09_done:
    sw    $t8, 4($a0)
    jr    $ra
    nop

/* =========================================================================
 * C10: Delay-slot exception (Cause.BD + EPC) + LL/SC atomicity (ERET clears LLBit)
 *   10a. Trigger deliberate SYSCALL in delay slot of `beq $zero, $zero, ...`:
 *        verify Cause.BD == 1, Cause.ExcCode == 8, EPC == &c10_branch.
 *   10b. Uninterrupted LL -> ADDIU -> SC on 0x8024_D250:
 *        verify SC returns 1 and memory updates 0x12345678 -> 0x12345679.
 *   10c. LL -> SYSCALL (handler runs ERET, clearing LLBit) -> SC:
 *        verify SC returns 0 and memory remains 0x12345679.
 *   obs[0] = cause_bd   (exp 1)
 *   obs[1] = exccode    (exp 8)
 *   obs[2] = cap_epc    (exp &c10_branch)
 *   obs[3] = exp_epc    (&c10_branch)
 *   obs[4] = sc_ok      (exp 1)
 *   obs[5] = mem_ok     (exp 0x12345679)
 *   obs[6] = sc_fail    (exp 0)
 *   obs[7] = mem_fail   (exp 0x12345679)
 * ========================================================================= */
litmus_c10:
    addiu $sp, $sp, -16
    sw    $s0, 0($sp)
    sw    $s1, 4($sp)
    sw    $s2, 8($sp)

    ori   $t9, $zero, 10
    sw    $t9, 0($a0)               /* test_id = 10 */

    lui   $t0, 0xA03F
    ori   $t0, $t0, 0xE800          /* EXC_DIAG */
    sw    $zero, 4($t0)             /* clear last_cause */
    sw    $zero, 8($t0)             /* clear last_epc */

    /* 10a: Delay-slot SYSCALL */
c10_branch:
    beq   $zero, $zero, c10_after_ds
    syscall 0
c10_after_ds:
    lw    $t1, 4($t0)               /* captured Cause */
    lw    $t2, 8($t0)               /* captured EPC */
    la    $t3, c10_branch           /* expected EPC */

    srl   $t4, $t1, 31              /* Cause.BD (0 or 1) */
    srl   $t5, $t1, 2
    andi  $t5, $t5, 0x1F            /* Cause.ExcCode */

    sw    $t4, 8($a0)               /* obs[0] = cause_bd */
    sw    $t5, 12($a0)              /* obs[1] = exccode */
    sw    $t2, 16($a0)              /* obs[2] = cap_epc */
    sw    $t3, 20($a0)              /* obs[3] = exp_epc */

    /* 10b: Uninterrupted LL/SC on 0x8024_D250 */
    lui   $t6, 0x8024
    ori   $t6, $t6, 0xD250
    lui   $t7, 0x1234
    ori   $t7, $t7, 0x5678
    sw    $t7, 0($t6)               /* seed 0x12345678 */

    ll    $v0, 0($t6)
    addiu $v0, $v0, 1               /* 0x12345679 */
    sc    $v0, 0($t6)               /* $v0 <- 1 on success */
    lw    $v1, 0($t6)               /* mem_ok (expect 0x12345679) */
    sw    $v0, 24($a0)              /* obs[4] = sc_ok */
    sw    $v1, 28($a0)              /* obs[5] = mem_ok */

    /* 10c: LL -> SYSCALL (ERET clears LLBit) -> SC (must return 0!) */
    ll    $s0, 0($t6)
    syscall 0
    lui   $s1, 0xBAD0
    ori   $s1, $s1, 0x0001
    sc    $s1, 0($t6)               /* $s1 <- 0 (LLBit cleared by ERET) */
    lw    $s2, 0($t6)               /* mem_fail (must remain 0x12345679) */
    sw    $s1, 32($a0)              /* obs[6] = sc_fail */
    sw    $s2, 36($a0)              /* obs[7] = mem_fail */

    /* Evaluate PASS */
    ori   $t8, $zero, 0
    ori   $t9, $zero, 1
    bne   $t4, $t9, .Lc10_done      /* BD == 1 */
    nop
    ori   $t9, $zero, 8
    bne   $t5, $t9, .Lc10_done      /* ExcCode == 8 */
    nop
    bne   $t2, $t3, .Lc10_done      /* EPC == &c10_branch */
    nop
    ori   $t9, $zero, 1
    bne   $v0, $t9, .Lc10_done      /* sc_ok == 1 */
    nop
    addiu $t7, $t7, 1               /* 0x12345679 */
    bne   $v1, $t7, .Lc10_done      /* mem_ok == 0x12345679 */
    nop
    bne   $s1, $zero, .Lc10_done    /* sc_fail == 0 */
    nop
    bne   $s2, $t7, .Lc10_done      /* mem_fail == 0x12345679 */
    nop
    ori   $t8, $zero, 1
.Lc10_done:
    sw    $t8, 4($a0)
    lw    $s0, 0($sp)
    lw    $s1, 4($sp)
    lw    $s2, 8($sp)
    jr    $ra
    addiu $sp, $sp, 16
