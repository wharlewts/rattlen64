/*
 * Handwritten MIPS III assembly kernels for Batch B (T08-T11) of the next 20
 * hardware differential probes (`next_ch.z64` and `next_ch-silent.z64`).
 *
 * Strictly `.section .text.probe_asm, "ax"`, `.set noreorder`, `.set noat`,
 * `.set mips3`. Assembled once and linked byte-identically into both normal
 * and `-silent` builds.
 *
 * Cases implemented:
 *   - 1080: Preflight SYSCALL exception control (mode="expected")
 *   - 1008 (T08): `cycle_ctc1_ce_pipeline`
 *       CTC1 FCSR = 0x1080 (Cause=Inexact | Enable=Inexact) followed immediately
 *       by (0) NOP, (1) MFC1 $t0, $f0, (2) MFC2 $t0, $9 (CU2=1).
 *   - 1009 (T09): `icache_smc_pipeline`
 *       Self-modifying code copied to KSEG0 0x8021_0000 (32B aligned), inline
 *       store patching `ori $v0, $zero, 0x1111` -> `0x2222` at +5..+8 insns:
 *       (a) param 0..3:  KSEG1 uncached store, no cache flush (+5..+8)
 *       (b) param 4..7:  KSEG0 store + explicit CACHE 0x19 Hit_WB_D (+5..+8)
 *       (c) param 8..11: KSEG0 store + CACHE 0x19 + CACHE 0x10 Hit_Inval_I (+5..+8)
 *       (d) param 12..13: branch delay slot KSEG1 store targeting next/same line
 *       (a-ctrl) param 14..15: KSEG0 cached store, no flush (+5, +8)
 *   - 1010 (T10): `hazard_sw_intr_window`
 *       Status = 0x3400_0301 (IM0=1, IM1=1, IE=1), MTC0 Cause = 0x0100 (IP0=1)
 *       followed after 0, 1, 2, 4 NOPs by MTC0 Cause = 0, with a dedicated
 *       bounded exception handler that clears Cause.IP0/IP1 before ERET.
 *   - 1011 (T11): `hazard_random_wired_early`
 *       MTC0 Wired = 20 -> 0, 1, 2, 5, 10 NOPs -> MFC0 Random,
 *       MTC0 Wired = 0  -> 0, 1, 5, 10 NOPs    -> MFC0 Random.
 *
 * Hardware references:
 *   - NEC VR4300 User's Manual (U10504EJ7V0UMJ1) §2.4, §5.3.2, §5.4, §6.4, §11.3
 *   - https://n64brew.dev/wiki/VR4300
 *   - https://github.com/MiSTer-devel/N64_MiSTer/blob/main/rtl/cpu_cop0.vhd
 *
 * Calling convention (o32):
 *   void probe_next_ch_case(NextChObs *out, uint32_t case_id, uint32_t param);
 *
 * NextChObs layout (8 x u32 = 32 bytes):
 *   +0x00 val          (primary observed value)
 *   +0x04 aux          (secondary observed value)
 *   +0x08 exc_count    (ExcDiag.exc_count)
 *   +0x0C first_cause  (ExcDiag.first_cause)
 *   +0x10 first_epc    (ExcDiag.first_epc)
 *   +0x14 first_status (ExcDiag.first_status)
 *   +0x18 base_pc      (reference PC / wired_val)
 *   +0x1C extra        (auxiliary metadata)
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3

    .globl probe_next_ch_case

    .equ EXCDIAG_HI,     0xA03F
    .equ EXCDIAG_LO,     0xE800
    .equ MAX_EXC_LIM,    4
    .equ SMC_K0_HI,      0x8021
    .equ SMC_K1_HI,      0xA021

/* =========================================================================
 * Entry dispatcher (FIRST symbol in .text.probe_asm)
 * ========================================================================= */
    .balign 32
probe_next_ch_case:
    addiu $sp, $sp, -32
    sw    $ra, 28($sp)
    sw    $s0, 24($sp)
    sw    $s1, 20($sp)
    sw    $s2, 16($sp)
    sw    $s3, 12($sp)
    sw    $s4, 8($sp)
    sw    $s5, 4($sp)
    sw    $s6, 0($sp)

    move  $s0, $a0                  /* $s0 = NextChObs *out */
    move  $s1, $a1                  /* $s1 = case_id */
    move  $s2, $a2                  /* $s2 = param */

    sw    $zero, 0x00($s0)
    sw    $zero, 0x04($s0)
    sw    $zero, 0x08($s0)
    sw    $zero, 0x0C($s0)
    sw    $zero, 0x10($s0)
    sw    $zero, 0x14($s0)
    sw    $zero, 0x18($s0)
    sw    $zero, 0x1C($s0)

    /* Ensure Compare is far in the past so Cause.IP7 stays 0 */
    mfc0  $t0, $9
    lui   $t1, 0x0010
    subu  $t0, $t0, $t1
    mtc0  $t0, $11
    nop
    nop

    ori   $t0, $zero, 1080
    beq   $s1, $t0, .Lcase_1080
    nop
    ori   $t0, $zero, 1008
    beq   $s1, $t0, .Lcase_1008
    nop
    ori   $t0, $zero, 1009
    beq   $s1, $t0, .Lcase_1009
    nop
    ori   $t0, $zero, 1010
    beq   $s1, $t0, .Lcase_1010
    nop
    ori   $t0, $zero, 1011
    beq   $s1, $t0, .Lcase_1011
    nop

.Lnext_ch_return:
    /* Restore canonical clean CP0/CP1 state */
    lui   $t0, 0x3400
    mtc0  $t0, $12                  /* Status = CU0|CU1|FR, IE=0, CU2=0 */
    mtc0  $zero, $13                /* Cause = 0 */
    mtc0  $zero, $6                 /* Wired = 0 */
    nop
    nop
    nop
    nop
    ctc1  $zero, $31                /* FCSR = 0 */
    nop
    nop

    lw    $s6, 0($sp)
    lw    $s5, 4($sp)
    lw    $s4, 8($sp)
    lw    $s3, 12($sp)
    lw    $s2, 16($sp)
    lw    $s1, 20($sp)
    lw    $s0, 24($sp)
    lw    $ra, 28($sp)
    jr    $ra
    addiu $sp, $sp, 32

/* =========================================================================
 * Helpers: ExcDiag arm & copy (0xA03F_E800)
 * ========================================================================= */
.Larm_excdiag:
    lui   $t0, EXCDIAG_HI
    ori   $t0, $t0, EXCDIAG_LO
    ori   $t1, $zero, 16
.Larm_clr_loop:
    sw    $zero, 0($t0)
    addiu $t0, $t0, 4
    addiu $t1, $t1, -1
    bne   $t1, $zero, .Larm_clr_loop
    nop
    lui   $t0, EXCDIAG_HI
    ori   $t0, $t0, EXCDIAG_LO
    ori   $t1, $zero, MAX_EXC_LIM
    sw    $t1, 0x04($t0)            /* max_exc = 4 */
    sw    $t8, 0x08($t0)            /* recovery_pc = $t8 */
    jr    $ra
    nop

.Lcopy_excdiag:
    lui   $t0, EXCDIAG_HI
    ori   $t0, $t0, EXCDIAG_LO
    lw    $t1, 0x00($t0)            /* exc_count */
    sw    $t1, 0x08($s0)
    lw    $t1, 0x0C($t0)            /* first_cause */
    sw    $t1, 0x0C($s0)
    lw    $t1, 0x10($t0)            /* first_epc */
    sw    $t1, 0x10($s0)
    lw    $t1, 0x14($t0)            /* first_status */
    sw    $t1, 0x14($s0)
    jr    $ra
    nop

/* =========================================================================
 * Case 1080: Preflight control — SYSCALL exception sanity check
 * ========================================================================= */
    .balign 32
.Lcase_1080:
    lui   $t0, 0x3400
    mtc0  $t0, $12                  /* Status = CU0|CU1|FR */
    nop
    nop
    nop
    nop
    la    $t8, .L1080_recover
    jal   .Larm_excdiag
    nop
.L1080_syscall_pc:
    syscall 0                       /* 0x0000000C -> ExcCode=8 (0x20) */
    nop
.L1080_recover:
    jal   .Lcopy_excdiag
    nop
    la    $t0, .L1080_syscall_pc
    sw    $t0, 0x18($s0)            /* out->base_pc = syscall PC */
    j     .Lnext_ch_return
    nop

/* =========================================================================
 * Case 1008 (T08): `cycle_ctc1_ce_pipeline`
 *   Arms FCSR = 0x0000_1080 (Cause=Inexact 0x1000 | Enable=Inexact 0x0080)
 *   via `CTC1 $t1, $31`, immediately followed by:
 *     param 0: NOP            (Status = 0x3400_0000)
 *     param 1: MFC1 $t0, $f0  (Status = 0x3400_0000, CU1=1)
 *     param 2: MFC2 $t0, $9   (Status = 0x7400_0000, CU1=1, CU2=1)
 *   Recovery path immediately clears FCSR = 0 (`ctc1 $zero, $31`).
 * ========================================================================= */
.Lcase_1008:
    beq   $s2, $zero, .L1008_k_0
    nop
    ori   $t0, $zero, 1
    beq   $s2, $t0, .L1008_k_1
    nop
    j     .L1008_k_2
    nop

    /* T08(a): CTC1 -> NOP */
    .balign 32
.L1008_k_0:
    lui   $t0, 0x3400               /* CU0|CU1|FR */
    mtc0  $t0, $12
    nop
    nop
    nop
    nop
    ctc1  $zero, $31                /* Clear FCSR before test */
    mtc1  $zero, $f0
    nop
    nop
    la    $t8, .L1008_rec_0
    jal   .Larm_excdiag
    nop
    ori   $t1, $zero, 0x1080        /* FCSR Cause=Inexact(0x1000) | Enable=Inexact(0x80) */
    j     .L1008_hot_0
    nop

    .balign 32
.L1008_hot_0:
.L1008_ctc1_0:
    ctc1  $t1, $31                  /* Triggers FPE (ExcCode=15 -> 0x3C) */
    nop                             /* Immediately following insn: NOP */
    nop
    nop
.L1008_rec_0:
    ctc1  $zero, $31                /* Clear FCSR immediately inside recovery */
    nop
    nop
    jal   .Lcopy_excdiag
    nop
    la    $t0, .L1008_ctc1_0
    sw    $t0, 0x18($s0)            /* out->base_pc = ctc1_pc */
    j     .Lnext_ch_return
    nop

    /* T08(b): CTC1 -> MFC1 $t0, $f0 */
    .balign 32
.L1008_k_1:
    lui   $t0, 0x3400               /* CU0|CU1|FR */
    mtc0  $t0, $12
    nop
    nop
    nop
    nop
    ctc1  $zero, $31
    lui   $t2, 0x1234
    ori   $t2, $t2, 0x5678
    mtc1  $t2, $f0
    nop
    nop
    la    $t8, .L1008_rec_1
    jal   .Larm_excdiag
    nop
    ori   $t1, $zero, 0x1080        /* FCSR Cause=Inexact | Enable=Inexact */
    j     .L1008_hot_1
    nop

    .balign 32
.L1008_hot_1:
.L1008_ctc1_1:
    ctc1  $t1, $31                  /* Triggers FPE */
    mfc1  $t0, $f0                  /* Immediately following insn: COP1 (0x44080000) */
    nop
    nop
.L1008_rec_1:
    ctc1  $zero, $31                /* Clear FCSR immediately inside recovery */
    nop
    nop
    jal   .Lcopy_excdiag
    nop
    la    $t0, .L1008_ctc1_1
    sw    $t0, 0x18($s0)            /* out->base_pc = ctc1_pc */
    j     .Lnext_ch_return
    nop

    /* T08(c): CTC1 -> MFC2 $t0, $9 (with CU2=1) */
    .balign 32
.L1008_k_2:
    lui   $t0, 0x7400               /* CU0|CU1|CU2|FR */
    mtc0  $t0, $12
    nop
    nop
    nop
    nop
    ctc1  $zero, $31
    nop
    nop
    la    $t8, .L1008_rec_2
    jal   .Larm_excdiag
    nop
    ori   $t1, $zero, 0x1080        /* FCSR Cause=Inexact | Enable=Inexact */
    j     .L1008_hot_2
    nop

    .balign 32
.L1008_hot_2:
.L1008_ctc1_2:
    ctc1  $t1, $31                  /* Triggers FPE */
    .word 0x48084800                /* mfc2 $t0, $9 (COP2; tests CE=2 latch!) */
    nop
    nop
.L1008_rec_2:
    ctc1  $zero, $31                /* Clear FCSR immediately inside recovery */
    lui   $t0, 0x3400               /* Restore CU2=0 */
    mtc0  $t0, $12
    nop
    nop
    jal   .Lcopy_excdiag
    nop
    la    $t0, .L1008_ctc1_2
    sw    $t0, 0x18($s0)            /* out->base_pc = ctc1_pc */
    j     .Lnext_ch_return
    nop

/* =========================================================================
 * Case 1009 (T09): `icache_smc_pipeline`
 *   Copies a tiny self-modifying routine into KSEG0 RDRAM at 0x8021_0000
 *   (32B aligned), cleans caches (Hit_WB_D + Hit_Inval_D + Hit_Inval_I),
 *   and calls 0x8021_0000.
 *
 *   Parameters:
 *     0..3:   (a) KSEG1 uncached store, no flush, target at +5, +6, +7, +8 insns
 *     4..7:   (b) KSEG0 cached store + CACHE 0x19 (Hit_WB_D), +5, +6, +7, +8
 *     8..11:  (c) KSEG0 cached store + CACHE 0x19 + CACHE 0x10, +5, +6, +7, +8
 *     12:     (d) Branch delay slot KSEG1 store -> target at +8 (next I-line 0x8021_0020)
 *     13:     (d) Branch delay slot KSEG1 store -> target at +4 (same I-line 0x8021_0010)
 *     14:     (a-ctrl) KSEG0 cached store, no flush, target at +5 (same line)
 *     15:     (a-ctrl) KSEG0 cached store, no flush, target at +8 (next line)
 *
 *   Outputs:
 *     out->val   = returned $v0 (0x1111 stale vs 0x2222 modified)
 *     out->aux   = post-call uncached RDRAM word at target (0x34021111 vs 0x34022222)
 *     out->extra = target_off (bytes from 0x8021_0000)
 * ========================================================================= */
    .balign 32
.Lcase_1009:
    /* Step 1: Zero 64 bytes (16 words) at 0x8021_0000 with NOPs */
    lui   $t0, SMC_K0_HI
    ori   $t1, $zero, 16
.L1009_zero_loop:
    sw    $zero, 0($t0)
    addiu $t0, $t0, 4
    addiu $t1, $t1, -1
    bne   $t1, $zero, .L1009_zero_loop
    nop

    /* Determine variant parameters:
     *   $s3 = target_off (byte offset of `ori $v0, $zero, 0x1111` from 0x8021_0000)
     *   $s4 = store base ($a0 passed to routine: 0xA021_0000 or 0x8021_0000)
     *   $s5 = mode (0=no_flush, 1=wb_d, 2=wb_d+inval_i, 3=branch_ds)
     */
    sltiu $t0, $s2, 12
    beq   $t0, $zero, .L1009_special
    nop

    /* params 0..11: group = param / 4 (0,1,2), dist_idx = param & 3 (0..3 -> d=5..8) */
    srl   $s5, $s2, 2               /* $s5 = mode (0, 1, or 2) */
    andi  $t1, $s2, 3               /* $t1 = 0..3 */
    addiu $t1, $t1, 5               /* $t1 = 5..8 */
    sll   $s3, $t1, 2               /* $s3 = target_off = (5..8) * 4 = 0x14..0x20 */
    bne   $s5, $zero, .L1009_use_k0
    nop
    lui   $s4, SMC_K1_HI            /* mode 0 (a): KSEG1 uncached store */
    j     .L1009_emit
    nop
.L1009_use_k0:
    lui   $s4, SMC_K0_HI            /* mode 1/2 (b/c): KSEG0 cached store */
    j     .L1009_emit
    nop

.L1009_special:
    ori   $t0, $zero, 12
    beq   $s2, $t0, .L1009_p12
    nop
    ori   $t0, $zero, 13
    beq   $s2, $t0, .L1009_p13
    nop
    ori   $t0, $zero, 14
    beq   $s2, $t0, .L1009_p14
    nop
    /* param 15: KSEG0 cached store, no flush, d=8 (0x20) */
    ori   $s5, $zero, 0
    ori   $s3, $zero, 0x20
    lui   $s4, SMC_K0_HI
    j     .L1009_emit
    nop

.L1009_p12:
    /* param 12: branch delay slot KSEG1 store -> next line 0x8021_0020 */
    ori   $s5, $zero, 3
    ori   $s3, $zero, 0x20
    lui   $s4, SMC_K1_HI
    j     .L1009_emit
    nop

.L1009_p13:
    /* param 13: branch delay slot KSEG1 store -> same line 0x8021_0010 */
    ori   $s5, $zero, 3
    ori   $s3, $zero, 0x10
    lui   $s4, SMC_K1_HI
    j     .L1009_emit
    nop

.L1009_p14:
    /* param 14: KSEG0 cached store, no flush, d=5 (0x14) */
    ori   $s5, $zero, 0
    ori   $s3, $zero, 0x14
    lui   $s4, SMC_K0_HI

.L1009_emit:
    lui   $t0, SMC_K0_HI            /* $t0 = 0x8021_0000 */

    /* Emit target `ori $v0, $zero, 0x1111` (0x34021111), `jr $ra` (0x03E00008), `nop` */
    addu  $t1, $t0, $s3
    lui   $t2, 0x3402
    ori   $t2, $t2, 0x1111
    sw    $t2, 0($t1)
    lui   $t2, 0x03E0
    ori   $t2, $t2, 0x0008
    sw    $t2, 4($t1)
    sw    $zero, 8($t1)

    /* Emit head instructions based on $s5 */
    ori   $t3, $zero, 3
    beq   $s5, $t3, .L1009_emit_branch_ds
    nop

    /* Modes 0, 1, 2: word 0 = `sw $a1, target_off($a0)` (0xAC850000 | target_off) */
    lui   $t2, 0xAC85
    or    $t2, $t2, $s3
    sw    $t2, 0x00($t0)

    beq   $s5, $zero, .L1009_sync_and_run
    nop

    /* Modes 1 & 2: word 1 = `cache 0x19, target_off($a0)` (Hit_WB_D: 0xBC990000 | off) */
    lui   $t2, 0xBC99
    or    $t2, $t2, $s3
    sw    $t2, 0x04($t0)

    ori   $t3, $zero, 1
    beq   $s5, $t3, .L1009_sync_and_run
    nop

    /* Mode 2: word 2 = `cache 0x10, target_off($a0)` (Hit_Inval_I: 0xBC900000 | off) */
    lui   $t2, 0xBC90
    or    $t2, $t2, $s3
    sw    $t2, 0x08($t0)
    j     .L1009_sync_and_run
    nop

.L1009_emit_branch_ds:
    /* Mode 3 (d):
     *   word 0 = `beq $zero, $zero, (target_off - 4) >> 2` (0x10000000 | rel)
     *   word 1 = `sw $a1, target_off($a0)` (in branch delay slot!)
     */
    addiu $t2, $s3, -4
    srl   $t2, $t2, 2
    lui   $t3, 0x1000
    or    $t2, $t3, $t2
    sw    $t2, 0x00($t0)

    lui   $t2, 0xAC85
    or    $t2, $t2, $s3
    sw    $t2, 0x04($t0)

.L1009_sync_and_run:
    /* Cleanly flush D-cache (Hit_WB_D + Hit_Inval_D) and invalidate I-cache (Hit_Inval_I) */
    lui   $t0, SMC_K0_HI
    cache 0x19, 0x00($t0)
    cache 0x19, 0x10($t0)
    cache 0x19, 0x20($t0)
    cache 0x19, 0x30($t0)
    cache 0x11, 0x00($t0)
    cache 0x11, 0x10($t0)
    cache 0x11, 0x20($t0)
    cache 0x11, 0x30($t0)
    cache 0x10, 0x00($t0)
    cache 0x10, 0x20($t0)
    nop
    nop
    nop
    nop

    /* Call self-modifying routine at 0x8021_0000 with:
     *   $a0 = store base ($s4: 0xA021_0000 or 0x8021_0000)
     *   $a1 = replacement word `ori $v0, $zero, 0x2222` (0x34022222)
     */
    move  $a0, $s4
    lui   $a1, 0x3402
    ori   $a1, $a1, 0x2222
    lui   $t9, SMC_K0_HI
    jalr  $ra, $t9
    ori   $v0, $zero, 0             /* delay slot: zero $v0 before call */

    /* Read back uncached RDRAM target word before cleaning D-cache */
    lui   $t0, SMC_K1_HI
    addu  $t0, $t0, $s3
    lw    $t4, 0($t0)               /* post_rdram_word */

    /* Clean up D-cache & I-cache lines at 0x8021_0000..0x8021_003F */
    lui   $t0, SMC_K0_HI
    cache 0x11, 0x00($t0)
    cache 0x11, 0x10($t0)
    cache 0x11, 0x20($t0)
    cache 0x11, 0x30($t0)
    cache 0x10, 0x00($t0)
    cache 0x10, 0x20($t0)
    nop
    nop

    sw    $v0, 0x00($s0)            /* out->val   = returned $v0 (0x1111 vs 0x2222) */
    sw    $t4, 0x04($s0)            /* out->aux   = post RDRAM target word */
    sw    $s3, 0x1C($s0)            /* out->extra = target_off */
    j     .Lnext_ch_return
    nop

/* =========================================================================
 * Case 1010 (T10): `hazard_sw_intr_window`
 *   Sets Status = 0x3400_0301 (CU0|CU1|FR|IM1|IM0|IE), then executes
 *   `MTC0 Cause = 0x0100` (assert IP0) followed after:
 *     param 0: 0 NOPs -> MTC0 Cause = 0
 *     param 1: 1 NOP  -> MTC0 Cause = 0
 *     param 2: 2 NOPs -> MTC0 Cause = 0
 *     param 3: 4 NOPs -> MTC0 Cause = 0 (control: guaranteed interrupt!)
 *
 *   Installs temporary bounded handler `.Lswint_exc_handler` at 0x8000_0180
 *   that snapshots ExcDiag FIRST, then clears Cause.IP0/IP1 BEFORE `eret`
 *   so it NEVER loops, and restores the original 0x8000_0180 vector on exit.
 * ========================================================================= */
    .balign 16
.Lswint_exc_handler:
    lui   $k1, EXCDIAG_HI
    ori   $k1, $k1, EXCDIAG_LO

    lw    $k0, 0x00($k1)
    bne   $k0, $zero, .Lswint_save_last
    nop
    mfc0  $k0, $13                  /* Cause */
    sw    $k0, 0x0C($k1)            /* first_cause */
    mfc0  $k0, $14                  /* EPC */
    sw    $k0, 0x10($k1)            /* first_epc */
    mfc0  $k0, $12                  /* Status */
    sw    $k0, 0x14($k1)            /* first_status */
    mfc0  $k0, $8                   /* BadVAddr */
    sw    $k0, 0x18($k1)            /* first_badvaddr */
    mfc0  $k0, $9                   /* Count */
    sw    $k0, 0x1C($k1)            /* first_count */

.Lswint_save_last:
    mfc0  $k0, $13
    sw    $k0, 0x20($k1)
    mfc0  $k0, $14
    sw    $k0, 0x24($k1)
    mfc0  $k0, $12
    sw    $k0, 0x28($k1)
    mfc0  $k0, $8
    sw    $k0, 0x2C($k1)
    mfc0  $k0, $9
    sw    $k0, 0x30($k1)

    lw    $k0, 0x00($k1)
    addiu $k0, $k0, 1
    sw    $k0, 0x00($k1)

    /* Clear Cause.IP0 & Cause.IP1 BEFORE ERET so interrupt NEVER re-triggers */
    mtc0  $zero, $13
    nop
    nop
    nop

    /* Bound re-entry via max_exc */
    lw    $k1, 0x04($k1)            /* max_exc */
    beq   $k1, $zero, .Lswint_do_rec
    nop
    sltu  $k0, $k1, $k0
    beq   $k0, $zero, .Lswint_do_rec
    nop

    /* Overflowed: mark overflowed=1 and force IE=0 */
    lui   $k1, EXCDIAG_HI
    ori   $k1, $k1, EXCDIAG_LO
    ori   $k0, $zero, 1
    sw    $k0, 0x34($k1)
    lui   $k0, 0x3400
    ori   $k0, $k0, 0x0002          /* EXL=1, IE=0 */
    mtc0  $k0, $12
    nop
    nop
    nop

.Lswint_do_rec:
    lui   $k1, EXCDIAG_HI
    ori   $k1, $k1, EXCDIAG_LO
    lw    $k0, 0x08($k1)            /* recovery_pc */
    mtc0  $k0, $14                  /* EPC = recovery_pc */
    nop
    nop
    nop
    eret
    nop

.macro HAZARD_1010_KERNEL idx, nops_cnt
    .balign 32
.L1010_k_\idx:
    ori   $t9, $zero, 2             /* 2 passes: pass 0 warmup, pass 1 measured */
.L1010_pass_\idx:
    lui   $t0, 0x3400
    mtc0  $t0, $12                  /* IE=0 */
    mtc0  $zero, $13                /* Cause=0 */
    nop
    nop
    nop
    nop

    la    $t8, .L1010_rec_\idx
    jal   .Larm_excdiag
    nop

    /* Enable IM0=1, IM1=1, IE=1 (0x3400_0301) and let Status settle */
    lui   $t0, 0x3400
    ori   $t0, $t0, 0x0301
    mtc0  $t0, $12
    nop
    nop
    nop
    nop

    ori   $t1, $zero, 0x0100        /* Cause.IP0 = 1 */
    j     .L1010_hot_\idx
    nop

    .balign 32
.L1010_hot_\idx:
.L1010_mtc0_\idx:
    mtc0  $t1, $13                  /* Assert Cause.IP0 = 1 */
    .rept \nops_cnt
    nop
    .endr
    mtc0  $zero, $13                /* Clear Cause.IP0 = 0 after N NOPs */
    nop
    nop
    nop
    nop
.L1010_rec_\idx:
    lui   $t0, 0x3400
    mtc0  $t0, $12                  /* Disable IE=0 */
    mtc0  $zero, $13
    nop
    nop
    nop
    nop

    addiu $t9, $t9, -1
    bne   $t9, $zero, .L1010_pass_\idx
    nop

    la    $t0, .L1010_mtc0_\idx
    sw    $t0, 0x18($s0)            /* out->base_pc = mtc0_pc */
    j     .L1010_cleanup
    nop
.endm

    .balign 32
.Lcase_1010:
    /* Save original 4-word general exception vector at 0x8000_0180 */
    lui   $t0, 0x8000
    ori   $t0, $t0, 0x0180
    lw    $s3, 0x00($t0)
    lw    $s4, 0x04($t0)
    lw    $s5, 0x08($t0)
    lw    $s6, 0x0C($t0)

    /* Install 4-word trampoline to .Lswint_exc_handler using lui/ori/jr/nop */
    la    $t1, .Lswint_exc_handler
    srl   $t2, $t1, 16
    lui   $t3, 0x3C1A               /* lui $k0, hi */
    or    $t2, $t3, $t2
    andi  $t4, $t1, 0xFFFF
    lui   $t3, 0x375A               /* ori $k0, $k0, lo */
    or    $t4, $t3, $t4
    lui   $t5, 0x0340
    ori   $t5, $t5, 0x0008          /* jr $k0 */

    sw    $t2, 0x00($t0)
    sw    $t4, 0x04($t0)
    sw    $t5, 0x08($t0)
    sw    $zero, 0x0C($t0)
    cache 0x19, 0($t0)              /* Hit_WB_D */
    cache 0x10, 0($t0)              /* Hit_Inval_I */
    nop
    nop
    nop
    nop

    beq   $s2, $zero, .L1010_k_0
    nop
    ori   $t0, $zero, 1
    beq   $s2, $t0, .L1010_k_1
    nop
    ori   $t0, $zero, 2
    beq   $s2, $t0, .L1010_k_2
    nop
    j     .L1010_k_3
    nop

    HAZARD_1010_KERNEL 0, 0
    HAZARD_1010_KERNEL 1, 1
    HAZARD_1010_KERNEL 2, 2
    HAZARD_1010_KERNEL 3, 4

.L1010_cleanup:
    /* Restore original 0x8000_0180 general exception trampoline */
    lui   $t0, 0x8000
    ori   $t0, $t0, 0x0180
    sw    $s3, 0x00($t0)
    sw    $s4, 0x04($t0)
    sw    $s5, 0x08($t0)
    sw    $s6, 0x0C($t0)
    cache 0x19, 0($t0)
    cache 0x10, 0($t0)
    nop
    nop
    nop
    nop

    jal   .Lcopy_excdiag
    nop
    j     .Lnext_ch_return
    nop

/* =========================================================================
 * Case 1011 (T11): `hazard_random_wired_early`
 *   Sets Wired = wired_val (`MTC0 $t0, $6`, resets Random = 31 on VR4300i),
 *   then reads `MFC0 Random` immediately after `nops_cnt` NOPs, plus a
 *   back-to-back second `MFC0 Random` to observe immediate step behavior.
 *     param 0..4: Wired = 20, nops = 0, 1, 2, 5, 10
 *     param 5..8: Wired = 0,  nops = 0, 1, 5, 10
 *
 *   Outputs:
 *     out->val     = r_early (raw Random after N NOPs)
 *     out->aux     = r_next  (raw Random 1 insn later)
 *     out->base_pc = wired_val
 *     out->extra   = nops_cnt
 * ========================================================================= */
.macro HAZARD_1011_KERNEL idx, wired_val, nops_cnt
    .balign 32
.L1011_k_\idx:
    ori   $s3, $zero, 2             /* 2 passes: pass 0 warmup, pass 1 measured */
.L1011_pass_\idx:
    /* Pre-advance Random away from 31 deterministically so 0-NOP read can
     * distinguish stale pre-write Random from post-write reset value 31. */
    mtc0  $zero, $6                 /* Wired = 0 (Random = 31) */
    nop
    nop
    nop
    nop
    nop
    nop
    nop
    nop
    ori   $t0, $zero, \wired_val
    j     .L1011_hot_\idx
    nop

    .balign 32
.L1011_hot_\idx:
    mtc0  $t0, $6                   /* Producer: Wired = wired_val */
    .rept \nops_cnt
    nop
    .endr
    mfc0  $t2, $1                   /* Consumer: early Random read after N NOPs */
    mfc0  $t3, $1                   /* Immediate follow-up Random read */

    addiu $s3, $s3, -1
    bne   $s3, $zero, .L1011_pass_\idx
    nop

    mtc0  $zero, $6                 /* Restore Wired = 0 */
    nop
    nop
    nop
    nop

    sw    $t2, 0x00($s0)            /* out->val     = r_early */
    sw    $t3, 0x04($s0)            /* out->aux     = r_next */
    ori   $t0, $zero, \wired_val
    sw    $t0, 0x18($s0)            /* out->base_pc = wired_val */
    ori   $t0, $zero, \nops_cnt
    sw    $t0, 0x1C($s0)            /* out->extra   = nops_cnt */
    j     .Lnext_ch_return
    nop
.endm

    .balign 32
.Lcase_1011:
    beq   $s2, $zero, .L1011_k_0
    nop
    ori   $t0, $zero, 1
    beq   $s2, $t0, .L1011_k_1
    nop
    ori   $t0, $zero, 2
    beq   $s2, $t0, .L1011_k_2
    nop
    ori   $t0, $zero, 3
    beq   $s2, $t0, .L1011_k_3
    nop
    ori   $t0, $zero, 4
    beq   $s2, $t0, .L1011_k_4
    nop
    ori   $t0, $zero, 5
    beq   $s2, $t0, .L1011_k_5
    nop
    ori   $t0, $zero, 6
    beq   $s2, $t0, .L1011_k_6
    nop
    ori   $t0, $zero, 7
    beq   $s2, $t0, .L1011_k_7
    nop
    j     .L1011_k_8
    nop

    HAZARD_1011_KERNEL 0, 20, 0
    HAZARD_1011_KERNEL 1, 20, 1
    HAZARD_1011_KERNEL 2, 20, 2
    HAZARD_1011_KERNEL 3, 20, 5
    HAZARD_1011_KERNEL 4, 20, 10
    HAZARD_1011_KERNEL 5,  0, 0
    HAZARD_1011_KERNEL 6,  0, 1
    HAZARD_1011_KERNEL 7,  0, 5
    HAZARD_1011_KERNEL 8,  0, 10
