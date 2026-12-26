/*
 * Handwritten MIPS III assembly kernels for Batch D (T18-T20) hardware
 * differential probes (`next_cf.z64` and `next_cf-silent.z64`).
 *
 * Strictly `.set noreorder`, `.set noat`, `.set mips3`, `.section .text.probe_asm, "ax"`.
 * Assembled ONCE and linked byte-identically into `next_cf.z64` and `next_cf-silent.z64`.
 *
 * Covered probes:
 *   - Preflight 1082: FPU FCR0 readback + clean FCSR = 0x01000000 (FS=1)
 *   - T18 (1018) `icache_hit_wb_disjoint`:
 *       Target buffer at 0x8023_0000 (I-cache set 0, disjoint from .text.probe_asm)
 *       (a) CACHE 0x08 (Index_Store_Tag_I) + CACHE 0x04 (Index_Load_Tag_I) + CACHE 0x00
 *       (b) Execute code at 0x8023_0000, overwrite RDRAM via KSEG1, CACHE 0x18 (Hit_WB_I)
 *       (c) CACHE 0x10 (Hit_Inval_I) -> verify re-fetch executes updated code
 *       (d) Unaligned CACHE 0x19 at 0x8023_0041, +2, +3 (tests align_mask=3 in exec_cache_n64)
 *   - T19 (1019) `mi_repeat_partial_double_edge`:
 *       Exhaustive SDL (0..7 at 0xA024_0000..7), SDR (0..7 at 0xA024_0100..7),
 *       SWL (0..3 at 0xA024_0200..3), SWR (0..3 at 0xA024_0300..3) with MI_MODE Repeat=0x010F
 *   - T20 (1020) `fpu_nan_ftz_parity`:
 *       VR4300i IEEE-754-1985 QNaN vs SNaN across MOV.{S,D}, ADD.{S,D},
 *       CVT.{D.S,S.D,W.S,L.D}, C.EQ.S vs C.SEQ.S, subnormal inputs & FS=1 vs FS=0 underflow
 *
 * Hardware references:
 *   - NEC VR4300 User's Manual (U10504EJ7V0UMJ1) Ch. 7, 8, 11, 16, 17
 *   - https://n64brew.dev/wiki/MIPS_Interface
 *   - crates/n64/src/mem.rt (repeat_partial_double :659, exec_cache_n64 :888)
 *   - crates/vr4300/src/cop1.rt & crates/cache/src/ops.rt
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3

    .globl probe_t20_preflight
    .globl probe_t18_tag_ops
    .globl probe_t18_hit_wb_and_inval
    .globl probe_t18_unaligned_cache19
    .globl probe_t19_mi_repeat_unaligned
    .globl probe_t20_fpu_op

    .equ MI_REG_HI,  0xA430
    .equ EXCDIAG_HI, 0xA03F
    .equ EXCDIAG_LO, 0xE800

/* =========================================================================
 * Preflight 1082: FPU FCR0 readback + clean FCSR = 0x01000000 (FS=1)
 * void probe_t20_preflight(uint32_t out[3]);
 *   out[0] = FCR0
 *   out[1] = FCSR readback after writing 0x01000000
 *   out[2] = COP0 Status
 * ========================================================================= */
    .balign 16
probe_t20_preflight:
    cfc1  $t0, $0                   /* Read FCR0 (Imp/Rev) */
    nop
    lui   $t1, 0x0100               /* FS=1, all Cause/Enable/Flags/RM = 0 */
    ctc1  $t1, $31                  /* Write FCSR */
    nop
    nop
    cfc1  $t2, $31                  /* Read back FCSR */
    nop
    mfc0  $t3, $12                  /* Read COP0 Status */
    nop
    sw    $t0, 0($a0)
    sw    $t2, 4($a0)
    sw    $t3, 8($a0)
    jr    $ra
    nop

/* =========================================================================
 * T18(a): CACHE 0x08 (Index_Store_Tag_I) + CACHE 0x04 (Index_Load_Tag_I)
 *         + CACHE 0x00 (Index_Invalidate_I) on set 0 (0x8023_0000)
 * void probe_t18_tag_ops(uint32_t out[4]);
 *   out[0] = TagLo after storing 0x0002_3080 (valid=1, bit6=0, tag=0x00230)
 *   out[1] = TagLo after storing 0x0002_30C0 (valid=1, bit6=1, tag=0x00230)
 *   out[2] = TagLo after storing 0x0005_A000 (valid=0, bit6=0, tag=0x005A0)
 *   out[3] = TagLo after CACHE 0x00 (Index_Invalidate_I) on 0x8023_0000
 * ========================================================================= */
    .balign 16
probe_t18_tag_ops:
    lui   $t0, 0x8023               /* 0x8023_0000 -> I-cache set 0, tag 0x00230 */
    lui   $t8, 0x0FFF
    ori   $t8, $t8, 0xFFC0          /* TagLo clobber pattern */

    /* 1. Store valid tag 0x0002_3080 -> clobber TagLo -> Index_Load_Tag_I */
    lui   $t1, 0x0002
    ori   $t1, $t1, 0x3080
    mtc0  $t1, $28                  /* TagLo = 0x0002_3080 */
    nop
    nop
    cache 0x08, 0($t0)              /* Index_Store_Tag_I */
    nop
    mtc0  $t8, $28                  /* Clobber TagLo */
    nop
    nop
    cache 0x04, 0($t0)              /* Index_Load_Tag_I */
    nop
    nop
    mfc0  $t4, $28                  /* out[0] */

    /* 2. Store valid+bit6 tag 0x0002_30C0 -> clobber TagLo -> Index_Load_Tag_I */
    lui   $t1, 0x0002
    ori   $t1, $t1, 0x30C0
    mtc0  $t1, $28
    nop
    nop
    cache 0x08, 0($t0)
    nop
    mtc0  $zero, $28
    nop
    nop
    cache 0x04, 0($t0)
    nop
    nop
    mfc0  $t5, $28                  /* out[1] */

    /* 3. Store invalid tag 0x0005_A000 -> clobber TagLo -> Index_Load_Tag_I */
    lui   $t1, 0x0005
    ori   $t1, $t1, 0xA000
    mtc0  $t1, $28
    nop
    nop
    cache 0x08, 0($t0)
    nop
    mtc0  $t8, $28
    nop
    nop
    cache 0x04, 0($t0)
    nop
    nop
    mfc0  $t6, $28                  /* out[2] */

    /* 4. Re-seed valid tag 0x0005_A080, then CACHE 0x00 (Index_Invalidate_I) on 0x8023_0000 */
    lui   $t1, 0x0005
    ori   $t1, $t1, 0xA080
    mtc0  $t1, $28
    nop
    nop
    cache 0x08, 0($t0)
    nop
    cache 0x00, 0($t0)              /* Index_Invalidate_I */
    nop
    mtc0  $t8, $28
    nop
    nop
    cache 0x04, 0($t0)              /* Index_Load_Tag_I */
    nop
    nop
    mfc0  $t7, $28                  /* out[3] */

    /* Cleanly leave I-cache set 0 invalid */
    mtc0  $zero, $28
    nop
    nop
    cache 0x08, 0($t0)
    nop

    sw    $t4, 0($a0)
    sw    $t5, 4($a0)
    sw    $t6, 8($a0)
    sw    $t7, 12($a0)
    jr    $ra
    nop

/* =========================================================================
 * T18(b)+(c): Execute code at 0x8023_0000 (I-cache set 0), overwrite RDRAM
 * via KSEG1, execute CACHE 0x18 (Hit_WB_I), then CACHE 0x10 (Hit_Inval_I).
 * void probe_t18_hit_wb_and_inval(uint32_t out[8]);
 *   out[0] = ret_a            (first call to 0x8023_0000, exp 0x1111)
 *   out[1] = ret_stale        (call after KSEG1 overwrite, exp 0x1111)
 *   out[2] = rdram_before_wb  (KSEG1 word 0 before CACHE 0x18, exp 0x24022222)
 *   out[3] = rdram_after_wb   (KSEG1 word 0 after CACHE 0x18)
 *   out[4] = taglo_after_wb   (Index_Load_Tag_I after CACHE 0x18)
 *   out[5] = ret_before_inval (call after re-writing Code B to KSEG1, before CACHE 0x10)
 *   out[6] = taglo_after_inval(Index_Load_Tag_I after CACHE 0x10)
 *   out[7] = ret_after_inval  (call after CACHE 0x10, exp 0x2222)
 * ========================================================================= */
    .balign 16
probe_t18_hit_wb_and_inval:
    addiu $sp, $sp, -32
    sw    $ra, 28($sp)
    sw    $s0, 24($sp)
    sw    $s1, 20($sp)
    sw    $s2, 16($sp)
    sw    $s3, 12($sp)

    move  $s0, $a0                  /* $s0 = out[] */
    lui   $s1, 0x8023               /* $s1 = KSEG0 0x8023_0000 (I-cache set 0) */
    lui   $s2, 0xA023               /* $s2 = KSEG1 0xA023_0000 */

    /* Clear D-cache lines & I-cache set 0 */
    cache 0x11, 0($s1)              /* Hit_Invalidate_D +0x00 */
    cache 0x11, 16($s1)             /* Hit_Invalidate_D +0x10 */
    mtc0  $zero, $28
    nop
    nop
    cache 0x08, 0($s1)              /* Index_Store_Tag_I (invalid) */
    nop

    /* Write Code A to backing RDRAM via KSEG1:
     *   +0x00: addiu $v0, $zero, 0x1111  (0x2402_1111)
     *   +0x04: jr    $ra                 (0x03E0_0008)
     *   +0x08..+0x1C: nop                (0x0000_0000) */
    lui   $t0, 0x2402
    ori   $t0, $t0, 0x1111
    lui   $t1, 0x03E0
    ori   $t1, $t1, 0x0008
    sw    $t0, 0($s2)
    sw    $t1, 4($s2)
    sw    $zero, 8($s2)
    sw    $zero, 12($s2)
    sw    $zero, 16($s2)
    sw    $zero, 20($s2)
    sw    $zero, 24($s2)
    sw    $zero, 28($s2)

    /* Call Code A via KSEG0 -> populates I-cache set 0 */
    jalr  $s1
    nop
    sw    $v0, 0($s0)               /* out[0] = ret_a */

    /* Overwrite backing RDRAM word 0 via KSEG1 with Code B: addiu $v0, $zero, 0x2222 */
    lui   $s3, 0x2402
    ori   $s3, $s3, 0x2222
    sw    $s3, 0($s2)

    /* Call again BEFORE Hit_WB_I -> confirm I-cache hit still runs Code A */
    jalr  $s1
    nop
    sw    $v0, 4($s0)               /* out[1] = ret_stale */

    /* Capture RDRAM word 0 before Hit_WB_I */
    lw    $t2, 0($s2)
    sw    $t2, 8($s0)               /* out[2] = rdram_before_wb */

    /* Execute CACHE 0x18 (Hit_WB_I) on 0x8023_0000 */
    cache 0x18, 0($s1)
    nop
    nop

    /* Check whether Hit_WB_I wrote I-cache Code A back into RDRAM! */
    lw    $t3, 0($s2)
    sw    $t3, 12($s0)              /* out[3] = rdram_after_wb */

    /* Inspect I-cache tag state after Hit_WB_I */
    mtc0  $zero, $28
    nop
    nop
    cache 0x04, 0($s1)              /* Index_Load_Tag_I */
    nop
    nop
    mfc0  $t4, $28
    sw    $t4, 16($s0)              /* out[4] = taglo_after_wb */

    /* Subtest (c): Re-write Code B to KSEG1 (independent of Hit_WB_I outcome) */
    sw    $s3, 0($s2)

    /* Call before Hit_Inval_I (should still run cached Code A if line stayed valid) */
    jalr  $s1
    nop
    sw    $v0, 20($s0)              /* out[5] = ret_before_inval */

    /* Execute CACHE 0x10 (Hit_Inval_I) on 0x8023_0000 */
    cache 0x10, 0($s1)
    nop
    nop

    /* Inspect I-cache tag state after Hit_Inval_I */
    lui   $t5, 0x0FFF
    ori   $t5, $t5, 0xFFC0
    mtc0  $t5, $28
    nop
    nop
    cache 0x04, 0($s1)              /* Index_Load_Tag_I */
    nop
    nop
    mfc0  $t6, $28
    sw    $t6, 24($s0)              /* out[6] = taglo_after_inval */

    /* Call after Hit_Inval_I -> must re-fetch Code B (0x2222) from RDRAM! */
    jalr  $s1
    nop
    sw    $v0, 28($s0)              /* out[7] = ret_after_inval */

    /* Cleanly invalidate I-cache set 0 before returning */
    cache 0x10, 0($s1)
    nop

    lw    $s3, 12($sp)
    lw    $s2, 16($sp)
    lw    $s1, 20($sp)
    lw    $s0, 24($sp)
    lw    $ra, 28($sp)
    jr    $ra
    addiu $sp, $sp, 32

/* =========================================================================
 * T18(d): Unaligned CACHE 0x19 (Hit_WB_D) at 0x8023_0040 + off (off=1,2,3)
 * Testing align_mask=3 in rattlen64 `exec_cache_n64` (`mem.rt:888`).
 * void probe_t18_unaligned_cache19(uint32_t off, uint32_t out[4]);
 *   out[0] = exc_count
 *   out[1] = first_cause
 *   out[2] = first_badvaddr
 *   out[3] = k1_after (0xCAFE0000|off if WB occurred, 0xAAAA0000|off if not)
 * ========================================================================= */
    .balign 16
probe_t18_unaligned_cache19:
    lui   $t0, 0x8023
    ori   $t0, $t0, 0x0040          /* KSEG0 0x8023_0040 */
    lui   $t1, 0xA023
    ori   $t1, $t1, 0x0040          /* KSEG1 0xA023_0040 */

    /* Clear D-cache line 0x8023_0040, seed KSEG1 = 0xAAAA0000|off */
    cache 0x11, 0($t0)
    lui   $t2, 0xAAAA
    or    $t2, $t2, $a0
    sw    $t2, 0($t1)

    /* Dirty D-cache line via KSEG0 = 0xCAFE0000|off */
    lui   $t3, 0xCAFE
    or    $t3, $t3, $a0
    sw    $t3, 0($t0)

    /* Zero ExcDiag at 0xA03F_E800 (16 words) and arm bounded recovery */
    lui   $t4, EXCDIAG_HI
    ori   $t4, $t4, EXCDIAG_LO
    move  $t5, $t4
    ori   $t6, $zero, 16
.Lt18d_clr:
    sw    $zero, 0($t5)
    addiu $t5, $t5, 4
    addiu $t6, $t6, -1
    bne   $t6, $zero, .Lt18d_clr
    nop

    ori   $t6, $zero, 4
    sw    $t6, 0x04($t4)            /* max_exc = 4 */
    la    $t6, .Lt18d_recover
    sw    $t6, 0x08($t4)            /* recovery_pc */

    /* Dispatch exact offset 1, 2, or 3 */
    ori   $t7, $zero, 1
    beq   $a0, $t7, .Lt18d_off1
    nop
    ori   $t7, $zero, 2
    beq   $a0, $t7, .Lt18d_off2
    nop
    /* off == 3 */
    cache 0x19, 3($t0)
    j     .Lt18d_recover
    nop

.Lt18d_off1:
    cache 0x19, 1($t0)
    j     .Lt18d_recover
    nop

.Lt18d_off2:
    cache 0x19, 2($t0)
    nop

.Lt18d_recover:
    /* Disarm recovery_pc */
    lui   $t4, EXCDIAG_HI
    ori   $t4, $t4, EXCDIAG_LO
    sw    $zero, 0x08($t4)

    /* Read KSEG1 backing RDRAM word */
    lui   $t1, 0xA023
    ori   $t1, $t1, 0x0040
    lw    $t8, 0($t1)

    /* Clean up D-cache line (aligned Hit_Invalidate_D) */
    lui   $t0, 0x8023
    ori   $t0, $t0, 0x0040
    cache 0x11, 0($t0)

    /* Capture ExcDiag results */
    lw    $t5, 0x00($t4)            /* exc_count */
    lw    $t6, 0x0C($t4)            /* first_cause */
    lw    $t7, 0x18($t4)            /* first_badvaddr */

    sw    $t5, 0($a1)
    sw    $t6, 4($a1)
    sw    $t7, 8($a1)
    sw    $t8, 12($a1)
    jr    $ra
    nop

/* =========================================================================
 * T19: MI Repeat Mode (0x010F = 16 B) + unaligned uncached stores
 *      SDL (op=0, off=0..7 at 0xA024_0000+off)
 *      SDR (op=1, off=0..7 at 0xA024_0100+off)
 *      SWL (op=2, off=0..3 at 0xA024_0200+off)
 *      SWR (op=3, off=0..3 at 0xA024_0300+off)
 * Uses 64-bit GPR pattern 0xC1C2C3C4_D5D6D7D8 (all 8 bytes distinct from
 * 0xAA000000 | idx guard words). Zero memory stores between arming MI_MODE
 * and the measured unaligned store instruction.
 * void probe_t19_mi_repeat_unaligned(uint32_t op_kind, uint32_t off, uint32_t out[2]);
 *   out[0] = mode_armed
 *   out[1] = mode_after
 * ========================================================================= */
    .balign 16
probe_t19_mi_repeat_unaligned:
    /* Target address: 0xA024_0000 + (op_kind << 8) + off */
    lui   $t0, 0xA024
    sll   $t6, $a0, 8
    or    $t0, $t0, $t6
    addu  $t0, $t0, $a1

    /* Build 64-bit value 0xC1C2C3C4_D5D6D7D8 in $t2 */
    lui   $t2, 0xC1C2
    ori   $t2, $t2, 0xC3C4
    dsll32 $t2, $t2, 0
    lui   $t3, 0xD5D6
    ori   $t3, $t3, 0xD7D8
    dsll32 $t3, $t3, 0
    dsrl32 $t3, $t3, 0
    or    $t2, $t2, $t3

    /* Arm MI_MODE Repeat for 16 bytes (0x010F) */
    lui   $t1, MI_REG_HI
    ori   $t4, $zero, 0x010F
    sw    $t4, 0x0000($t1)
    lw    $t5, 0x0000($t1)          /* mode_armed */

    /* Pure register dispatch to exact unaligned store (ZERO memory accesses!) */
    beq   $a0, $zero, .Lt19_sdl
    nop
    ori   $t7, $zero, 1
    beq   $a0, $t7, .Lt19_sdr
    nop
    ori   $t7, $zero, 2
    beq   $a0, $t7, .Lt19_swl
    nop
    /* op_kind == 3: SWR */
    swr   $t2, 0($t0)
    j     .Lt19_done
    nop

.Lt19_sdl:
    sdl   $t2, 0($t0)
    j     .Lt19_done
    nop

.Lt19_sdr:
    sdr   $t2, 0($t0)
    j     .Lt19_done
    nop

.Lt19_swl:
    swl   $t2, 0($t0)
    nop

.Lt19_done:
    lw    $t6, 0x0000($t1)          /* mode_after */
    sw    $t5, 0($a2)
    sw    $t6, 4($a2)
    jr    $ra
    nop

/* =========================================================================
 * T20: Bounded VR4300i COP1 FPU operation harness (NaNs, conversions,
 *      signaling/non-signaling compares, MOV bit preservation, subnormal/FTZ).
 * void probe_t20_fpu_op(uint32_t op_id,
 *                       uint32_t fcsr_init,
 *                       const uint32_t in_words[4],
 *                       uint32_t out[6]);
 *   in_words[0] = a_hi32, in_words[1] = a_lo32  -> loaded into 64-bit $f2
 *   in_words[2] = b_hi32, in_words[3] = b_lo32  -> loaded into 64-bit $f4
 *   $f6 pre-seeded to 0xDEAD_BEEF_DEAD_BEEF before operation.
 *   op_id:
 *     0 = mov.s   $f6, $f2
 *     1 = mov.d   $f6, $f2
 *     2 = add.s   $f6, $f2, $f4
 *     3 = add.d   $f6, $f2, $f4
 *     4 = cvt.d.s $f6, $f2
 *     5 = cvt.s.d $f6, $f2
 *     6 = cvt.w.s $f6, $f2
 *     7 = cvt.l.d $f6, $f2
 *     8 = c.eq.s  $f2, $f4
 *     9 = c.seq.s $f2, $f4
 *    10 = mul.s   $f6, $f2, $f4
 *   out[0] = res_lo32
 *   out[1] = res_hi32
 *   out[2] = fcsr_after
 *   out[3] = exc_count
 *   out[4] = first_cause
 *   out[5] = first_epc
 * ========================================================================= */
    .balign 16
probe_t20_fpu_op:
    /* Build 64-bit operand A into $f2 */
    lw    $t0, 0($a2)               /* a_hi32 */
    lw    $t1, 4($a2)               /* a_lo32 */
    dsll32 $t0, $t0, 0
    dsll32 $t1, $t1, 0
    dsrl32 $t1, $t1, 0
    or    $t0, $t0, $t1
    dmtc1 $t0, $f2

    /* Build 64-bit operand B into $f4 */
    lw    $t2, 8($a2)               /* b_hi32 */
    lw    $t3, 12($a2)              /* b_lo32 */
    dsll32 $t2, $t2, 0
    dsll32 $t3, $t3, 0
    dsrl32 $t3, $t3, 0
    or    $t2, $t2, $t3
    dmtc1 $t2, $f4

    /* Pre-seed $f6 = 0xDEAD_BEEF_DEAD_BEEF */
    lui   $t4, 0xDEAD
    ori   $t4, $t4, 0xBEEF
    dsll32 $t5, $t4, 0
    dsrl32 $t5, $t5, 0
    dsll32 $t4, $t4, 0
    or    $t4, $t4, $t5
    dmtc1 $t4, $f6
    nop

    /* Zero ExcDiag (16 words) and arm bounded recovery */
    lui   $t6, EXCDIAG_HI
    ori   $t6, $t6, EXCDIAG_LO
    move  $t7, $t6
    ori   $t8, $zero, 16
.Lt20_clr:
    sw    $zero, 0($t7)
    addiu $t7, $t7, 4
    addiu $t8, $t8, -1
    bne   $t8, $zero, .Lt20_clr
    nop

    ori   $t8, $zero, 4
    sw    $t8, 0x04($t6)            /* max_exc = 4 */
    la    $t8, .Lt20_recover
    sw    $t8, 0x08($t6)            /* recovery_pc */

    /* Program requested initial FCSR */
    ctc1  $a1, $31
    nop
    nop

    /* Dispatch op_id (0..10) */
    beq   $a0, $zero, .Lt20_op0
    nop
    ori   $t9, $zero, 1
    beq   $a0, $t9, .Lt20_op1
    nop
    ori   $t9, $zero, 2
    beq   $a0, $t9, .Lt20_op2
    nop
    ori   $t9, $zero, 3
    beq   $a0, $t9, .Lt20_op3
    nop
    ori   $t9, $zero, 4
    beq   $a0, $t9, .Lt20_op4
    nop
    ori   $t9, $zero, 5
    beq   $a0, $t9, .Lt20_op5
    nop
    ori   $t9, $zero, 6
    beq   $a0, $t9, .Lt20_op6
    nop
    ori   $t9, $zero, 7
    beq   $a0, $t9, .Lt20_op7
    nop
    ori   $t9, $zero, 8
    beq   $a0, $t9, .Lt20_op8
    nop
    ori   $t9, $zero, 9
    beq   $a0, $t9, .Lt20_op9
    nop
    /* op_id == 10: mul.s */
    mul.s $f6, $f2, $f4
    nop
    j     .Lt20_recover
    nop

.Lt20_op0:
    mov.s $f6, $f2
    nop
    j     .Lt20_recover
    nop

.Lt20_op1:
    mov.d $f6, $f2
    nop
    j     .Lt20_recover
    nop

.Lt20_op2:
    add.s $f6, $f2, $f4
    nop
    j     .Lt20_recover
    nop

.Lt20_op3:
    add.d $f6, $f2, $f4
    nop
    j     .Lt20_recover
    nop

.Lt20_op4:
    cvt.d.s $f6, $f2
    nop
    j     .Lt20_recover
    nop

.Lt20_op5:
    cvt.s.d $f6, $f2
    nop
    j     .Lt20_recover
    nop

.Lt20_op6:
    cvt.w.s $f6, $f2
    nop
    j     .Lt20_recover
    nop

.Lt20_op7:
    cvt.l.d $f6, $f2
    nop
    j     .Lt20_recover
    nop

.Lt20_op8:
    c.eq.s $f2, $f4
    nop
    j     .Lt20_recover
    nop

.Lt20_op9:
    c.seq.s $f2, $f4
    nop

.Lt20_recover:
    nop
    nop

    /* Disarm ExcDiag.recovery_pc */
    lui   $t6, EXCDIAG_HI
    ori   $t6, $t6, EXCDIAG_LO
    sw    $zero, 0x08($t6)

    /* Snapshot FCSR and 64-bit $f6 */
    cfc1  $t2, $31                  /* fcsr_after */
    dmfc1 $t0, $f6                  /* 64-bit result */
    nop
    nop
    dsrl32 $t1, $t0, 0              /* res_hi32 */
    sll   $t0, $t0, 0               /* res_lo32 */

    /* Snapshot ExcDiag fields */
    lw    $t3, 0x00($t6)            /* exc_count */
    lw    $t4, 0x0C($t6)            /* first_cause */
    lw    $t5, 0x10($t6)            /* first_epc */

    /* Restore clean FCSR = 0x0100_0000 (FS=1) */
    lui   $t7, 0x0100
    ctc1  $t7, $31
    nop
    nop

    sw    $t0, 0($a3)               /* out[0] = res_lo32 */
    sw    $t1, 4($a3)               /* out[1] = res_hi32 */
    sw    $t2, 8($a3)               /* out[2] = fcsr_after */
    sw    $t3, 12($a3)              /* out[3] = exc_count */
    sw    $t4, 16($a3)              /* out[4] = first_cause */
    sw    $t5, 20($a3)              /* out[5] = first_epc */
    jr    $ra
    nop
