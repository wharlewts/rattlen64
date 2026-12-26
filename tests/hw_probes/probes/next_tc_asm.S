/*
 * Handwritten MIPS III assembly kernels for Batch A (T01-T07) hardware
 * differential probes (`next_tc.z64` and `next_tc-silent.z64`).
 *
 * Strictly `.section .text.probe_asm, "ax"`, `.set noreorder`, `.set noat`,
 * `.set mips3`. Assembled ONCE into `next_tc_asm.o` and linked byte-identically
 * into both `next_tc.elf` and `next_tc-silent.elf`.
 *
 * Hardware references:
 *   - NEC VR4300 User's Manual (U10504EJ7V0UMJ1) §5.3.9 (Count), §5.3.10 (Compare),
 *     §5.4 / Table 5-28 (CP0 Hazards), §6.3 (Exception Priority & COP2), §16 (MIPS III)
 *   - https://n64brew.dev/wiki/VR4300
 *   - https://github.com/MiSTer-devel/N64_MiSTer/blob/main/rtl/cpu_cop0.vhd
 *
 * Calling convention (o32):
 *   void probe_next_tc_case(NextTcObs *out, uint32_t case_id, uint32_t arg0, uint32_t arg1);
 *   $a0 = out (12 x u32 = 48 bytes), $a1 = case_id (1000..1007), $a2 = arg0, $a3 = arg1
 *
 * Fixed uncached buffers (KSEG1, zero D-cache ambiguity):
 *   0xA03F_D000  Target sentinel: [0xDEADBEEF, 0xCAFEBABE, 0x11223344, 0x55667788]
 *   0xA03F_D020  Source data:     [0xFEDCBA98, 0x76543210]
 *   0xA03F_D080  BadVAddr seed base (unaligned LW +2 -> BadVAddr = 0xA03F_D082)
 *   0xA03F_E800  ExcDiag struct   (managed by common/exc_handler.S)
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3

    .globl probe_next_tc_case

    .equ EXCDIAG_HI,     0xA03F
    .equ EXCDIAG_LO,     0xE800
    .equ COP2BUF_HI,     0xA03F
    .equ COP2BUF_LO,     0xD000
    .equ MAX_EXC_LIM,    4
    .equ MAX_POLL_ITERS, 4096

/* =========================================================================
 * Entry dispatcher (FIRST and ONLY global symbol in .text.probe_asm so
 * verify_asm.py --check-symbols probe_next_tc_case audits every word).
 * ========================================================================= */
    .balign 32
probe_next_tc_case:
    addiu $sp, $sp, -40
    sw    $ra, 36($sp)
    sw    $s0, 32($sp)
    sw    $s1, 28($sp)
    sw    $s2, 24($sp)
    sw    $s3, 20($sp)
    sw    $s4, 16($sp)
    sw    $s5, 12($sp)
    sw    $s6, 8($sp)
    sw    $s7, 4($sp)

    move  $s0, $a0                  /* $s0 = NextTcObs *out */
    move  $s1, $a1                  /* $s1 = case_id */
    move  $s2, $a2                  /* $s2 = arg0 */
    move  $s3, $a3                  /* $s3 = arg1 */

    /* Zero all 12 output words */
    sw    $zero, 0x00($s0)
    sw    $zero, 0x04($s0)
    sw    $zero, 0x08($s0)
    sw    $zero, 0x0C($s0)
    sw    $zero, 0x10($s0)
    sw    $zero, 0x14($s0)
    sw    $zero, 0x18($s0)
    sw    $zero, 0x1C($s0)
    sw    $zero, 0x20($s0)
    sw    $zero, 0x24($s0)
    sw    $zero, 0x28($s0)
    sw    $zero, 0x2C($s0)

    ori   $t0, $zero, 1000
    beq   $s1, $t0, .Lcase_1000
    nop
    ori   $t0, $zero, 1001
    beq   $s1, $t0, .Lcase_1001
    nop
    ori   $t0, $zero, 1002
    beq   $s1, $t0, .Lcase_1002
    nop
    ori   $t0, $zero, 1003
    beq   $s1, $t0, .Lcase_1003
    nop
    ori   $t0, $zero, 1004
    beq   $s1, $t0, .Lcase_1004
    nop
    ori   $t0, $zero, 1005
    beq   $s1, $t0, .Lcase_1005
    nop
    ori   $t0, $zero, 1006
    beq   $s1, $t0, .Lcase_1006
    nop
    ori   $t0, $zero, 1007
    beq   $s1, $t0, .Lcase_1007
    nop

.Lnext_tc_return:
    /* Restore canonical clean CP0 Status = 0x3400_0000 (CU0=1, CU1=1, CU2=0, FR=1) */
    lui   $t0, 0x3400
    mtc0  $t0, $12
    nop
    nop
    nop
    nop

    /* Disarm ExcDiag recovery_pc */
    lui   $t0, EXCDIAG_HI
    ori   $t0, $t0, EXCDIAG_LO
    sw    $zero, 0x08($t0)

    lw    $s7, 4($sp)
    lw    $s6, 8($sp)
    lw    $s5, 12($sp)
    lw    $s4, 16($sp)
    lw    $s3, 20($sp)
    lw    $s2, 24($sp)
    lw    $s1, 28($sp)
    lw    $s0, 32($sp)
    lw    $ra, 36($sp)
    jr    $ra
    addiu $sp, $sp, 40

/* =========================================================================
 * Common helpers (internal labels only)
 * ========================================================================= */

/* Clear Cause.IP7 by setting Compare = Count - 0x10000. Clobbers $t0, $t1. */
.Lclear_ip7:
    mfc0  $t0, $9
    lui   $t1, 0x0001
    subu  $t0, $t0, $t1
    mtc0  $t0, $11
    nop
    nop
    nop
    jr    $ra
    nop

/* Reset ExcDiag (0xA03F_E800) and arm max_exc=4, recovery_pc=$t8. Clobbers $t0, $t1. */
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

/* Init uncached sentinel/source buffers at 0xA03F_D000 / 0xA03F_D020. Clobbers $t0, $t1. */
.Linit_buffers:
    lui   $t0, COP2BUF_HI
    ori   $t0, $t0, COP2BUF_LO

    lui   $t1, 0xDEAD
    ori   $t1, $t1, 0xBEEF
    sw    $t1, 0x00($t0)            /* 0xA03F_D000 = 0xDEADBEEF */
    lui   $t1, 0xCAFE
    ori   $t1, $t1, 0xBABE
    sw    $t1, 0x04($t0)            /* 0xA03F_D004 = 0xCAFEBABE */
    lui   $t1, 0x1122
    ori   $t1, $t1, 0x3344
    sw    $t1, 0x08($t0)            /* 0xA03F_D008 = 0x11223344 */
    lui   $t1, 0x5566
    ori   $t1, $t1, 0x7788
    sw    $t1, 0x0C($t0)            /* 0xA03F_D00C = 0x55667788 */

    lui   $t1, 0xFEDC
    ori   $t1, $t1, 0xBA98
    sw    $t1, 0x20($t0)            /* 0xA03F_D020 = 0xFEDCBA98 */
    lui   $t1, 0x7654
    ori   $t1, $t1, 0x3210
    sw    $t1, 0x24($t0)            /* 0xA03F_D024 = 0x76543210 */

    sw    $zero, 0x80($t0)          /* 0xA03F_D080 = 0x00000000 */
    sw    $zero, 0x84($t0)          /* 0xA03F_D084 = 0x00000000 */
    jr    $ra
    nop

/* Check whether target sentinel words [0xA03F_D000..0x0F] changed -> $v0 (0 or 1).
 * Clobbers $t0, $t1, $t2. */
.Lcheck_sentinel_changed:
    lui   $t0, COP2BUF_HI
    ori   $t0, $t0, COP2BUF_LO
    ori   $v0, $zero, 0

    lw    $t1, 0x00($t0)
    lui   $t2, 0xDEAD
    ori   $t2, $t2, 0xBEEF
    bne   $t1, $t2, .Lsent_dirty
    nop
    lw    $t1, 0x04($t0)
    lui   $t2, 0xCAFE
    ori   $t2, $t2, 0xBABE
    bne   $t1, $t2, .Lsent_dirty
    nop
    lw    $t1, 0x08($t0)
    lui   $t2, 0x1122
    ori   $t2, $t2, 0x3344
    bne   $t1, $t2, .Lsent_dirty
    nop
    lw    $t1, 0x0C($t0)
    lui   $t2, 0x5566
    ori   $t2, $t2, 0x7788
    bne   $t1, $t2, .Lsent_dirty
    nop
    jr    $ra
    nop
.Lsent_dirty:
    jr    $ra
    ori   $v0, $zero, 1

/* Preload COP2 latch ($9) with 64-bit value ($a0=hi, $a1=lo) with CU2=1 and
 * bounded ExcDiag protection. Clobbers $t0, $t1, $t8, $t9. */
.Lpreload_cop2_val:
    move  $t9, $ra
    lui   $t0, 0x7400               /* CU0=1, CU1=1, CU2=1, FR=1 */
    mtc0  $t0, $12
    nop
    nop
    nop
    la    $t8, .Lpreload_val_done
    jal   .Larm_excdiag
    nop
    dsll32 $t0, $a0, 0              /* hi << 32 */
    dsll32 $t1, $a1, 0
    dsrl32 $t1, $t1, 0              /* zero-extended lo */
    or    $t0, $t0, $t1             /* $t0 = (hi << 32) | lo */
    .word 0x48A84800                /* DMTC2 $t0, $9 */
    nop
    nop
.Lpreload_val_done:
    jr    $t9
    nop

/* Seed fresh CP0 BadVAddr sentinel = 0xA03F_D082 via known-good misaligned LW +2.
 * Returns observed post-seed BadVAddr in $v0. Clobbers $t0, $t1, $t8, $t9, $a0. */
.Lseed_badvaddr_sentinel:
    move  $t9, $ra
    lui   $t0, 0x3400               /* CU0=1, CU1=1, CU2=0, FR=1 */
    mtc0  $t0, $12
    nop
    nop
    nop
    la    $t8, .Lseed_bv_done
    jal   .Larm_excdiag
    nop
    lui   $a0, COP2BUF_HI
    ori   $a0, $a0, COP2BUF_LO + 0x80
    .word 0x8C880002                /* LW $t0, 2($a0) -> AdEL, BadVAddr = 0xA03F_D082 */
    nop
.Lseed_bv_done:
    mfc0  $v0, $8                   /* read live BadVAddr to confirm sentinel */
    nop
    jr    $t9
    nop

/* =========================================================================
 * Preflight 1000:
 *   arg0 == 0: CP0 Compare ($11) write/readback (arg1 = sentinel)
 *   arg0 == 1: SYSCALL sanity control (ExcCode=8, CE=0, BD=0, exc_count=1)
 * ========================================================================= */
.Lcase_1000:
    bne   $s2, $zero, .L1000_syscall
    nop

    /* 1000.0: Compare write/readback */
    mtc0  $s3, $11                  /* Compare = sentinel */
    nop
    nop
    nop
    mfc0  $t0, $11                  /* readback */
    nop
    sw    $t0, 0x00($s0)            /* w0 = readback */
    jal   .Lclear_ip7
    nop
    j     .Lnext_tc_return
    nop

.L1000_syscall:
    jal   .Lclear_ip7
    nop
    lui   $t0, 0x3400
    mtc0  $t0, $12
    nop
    nop
    nop
    la    $t8, .L1000_sys_rec
    jal   .Larm_excdiag
    nop
.L1000_sys_pc:
    .word 0x0000000C                /* SYSCALL 0 */
    nop
.L1000_sys_rec:
    lui   $t0, EXCDIAG_HI
    ori   $t0, $t0, EXCDIAG_LO
    lw    $t1, 0x0C($t0)            /* first_cause */
    sw    $t1, 0x00($s0)
    lw    $t1, 0x10($t0)            /* first_epc */
    sw    $t1, 0x04($s0)
    lw    $t1, 0x00($t0)            /* exc_count */
    sw    $t1, 0x08($s0)
    la    $t1, .L1000_sys_pc
    sw    $t1, 0x0C($s0)            /* expected syscall PC */
    j     .Lnext_tc_return
    nop

/* =========================================================================
 * T01 (1001): timer_boundary_3_2 — exact H3-vs-H4 tie-breaker
 *   arg0 = offset (3, 2, 4), arg1 = mode (0=normal, 1=branch-after, 2=delay-slot)
 * Preserves exact warmup (+500/+0), even/odd phase alignment, 3-insn write
 * window, bounded poll (MAX_POLL_ITERS=4096) with mfc0->srl hazard, and clean
 * twin immediate post-write snapshot.
 * ========================================================================= */
.macro NEXT_TIMER_MODE_KERNEL label_prefix, mode_num
    .balign 32
.L\label_prefix\()_entry:
    jal   .Lclear_ip7
    nop

    /* Pass A: Measured bounded poll loop (warmup +500, then measured +0) */
    ori   $t7, $zero, 500
10:
    mfc0  $t0, $9                   /* even/odd Count half-cycle alignment */
    mfc0  $t1, $9
    beq   $t0, $t1, 11f
    nop
    nop
11:
    mfc0  $t2, $9                   /* $t2 = count_before */
    addu  $a2, $t2, $s2             /* $a2 = count_before + offset */
    addu  $a2, $a2, $t7             /* +500 warmup, +0 measured */

.if \mode_num == 0
.L\label_prefix\()_mtc0_pc:
    mtc0  $a2, $11                  /* OP1: Compare = $a2 (0x40865800) */
    nop                             /* OP2: NOP */
    nop                             /* OP3: NOP */
.elseif \mode_num == 1
.L\label_prefix\()_mtc0_pc:
    mtc0  $a2, $11                  /* OP1: Compare = $a2 (0x40865800) */
    beq   $zero, $zero, 12f         /* OP2: b +1 (0x10000001) */
    nop                             /* OP3: delay slot NOP */
12:
.else
    beq   $zero, $zero, 12f         /* OP1: b +1 (0x10000001) */
.L\label_prefix\()_mtc0_pc:
    mtc0  $a2, $11                  /* OP2: delay slot Compare = $a2 (0x40865800) */
12:
    nop                             /* OP3: branch target NOP */
.endif

    lui   $v1, 0                    /* loop_count = 0 */
    ori   $t8, $zero, MAX_POLL_ITERS
    ori   $t9, $zero, 0             /* timed_out = 0 */
13:
    mfc0  $t4, $13                  /* Cause (direct hazard into srl) */
    srl   $t4, $t4, 15              /* Cause.IP7 -> bit 0 */
    andi  $t4, $t4, 1
    bne   $t4, $zero, 14f           /* IP7 == 1 -> exit poll */
    addiu $t8, $t8, -1              /* decrement independent bound */
    bne   $t8, $zero, 13b           /* continue while bound > 0 */
    addiu $v1, $v1, 1               /* loop_count++ in delay slot */
    ori   $t9, $zero, 1             /* reached MAX_POLL_ITERS -> timed_out = 1 */
14:
    bne   $t7, $zero, 10b           /* repeat once with warmup = 0 (hot I-cache) */
    addiu $t7, $t7, -500

    mfc0  $t5, $9                   /* count_after_loop */
    mfc0  $t6, $13                  /* cause_after_loop */

    sw    $t2, 0x00($s0)            /* w0: count_before */
    sw    $a2, 0x04($s0)            /* w1: compare_val */
    sw    $t5, 0x08($s0)            /* w2: count_after_loop */
    sw    $t6, 0x0C($s0)            /* w3: cause_after_loop */
    sw    $v1, 0x10($s0)            /* w4: loop_count */
    sw    $t9, 0x14($s0)            /* w5: timed_out */

    /* Pass B: Twin immediate post-write snapshot */
    jal   .Lclear_ip7
    nop

    ori   $t7, $zero, 500
20:
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, 21f
    nop
    nop
21:
    mfc0  $t2, $9                   /* count_before_twin */
    addu  $a2, $t2, $s2
    addu  $a2, $a2, $t7

.if \mode_num == 0
    mtc0  $a2, $11
    nop
    nop
.elseif \mode_num == 1
    mtc0  $a2, $11
    beq   $zero, $zero, 22f
    nop
22:
.else
    beq   $zero, $zero, 22f
    mtc0  $a2, $11
22:
    nop
.endif
    mfc0  $t5, $9                   /* count_after_write */
    mfc0  $t6, $13                  /* cause_after_write */
    mfc0  $t3, $12                  /* status_val */

    bne   $t7, $zero, 20b
    addiu $t7, $t7, -500

    sw    $t2, 0x18($s0)            /* w6: count_before_twin */
    sw    $t5, 0x1C($s0)            /* w7: count_after_write */
    sw    $t6, 0x20($s0)            /* w8: cause_after_write */
    sw    $t3, 0x24($s0)            /* w9: status_val */
    la    $t0, .L\label_prefix\()_mtc0_pc
    sw    $t0, 0x28($s0)            /* w10: mtc0_pc */

    jal   .Lclear_ip7
    nop
    j     .Lnext_tc_return
    nop
.endm

.Lcase_1001:
    beq   $s3, $zero, .Lt01_mode0_entry
    nop
    ori   $t0, $zero, 1
    beq   $s3, $t0, .Lt01_mode1_entry
    nop
    j     .Lt01_mode2_entry
    nop

    NEXT_TIMER_MODE_KERNEL t01_mode0, 0
    NEXT_TIMER_MODE_KERNEL t01_mode1, 1
    NEXT_TIMER_MODE_KERNEL t01_mode2, 2

/* =========================================================================
 * T02 (1002): timer_count_write_hazard
 *   arg0 = 0..3: MTC0 Count = 0x20000000 -> N NOPs -> MFC0 Count (from OLD=0x10000000)
 *   arg0 = 4:    MTC0 Count = Compare (0x30000000) directly -> check Cause.IP7
 *   arg0 = 5:    MTC0 Count = Compare - 1 (0x2FFFFFFF) control -> check Cause.IP7
 * ========================================================================= */
.macro COUNT_WRITE_HAZARD_KERNEL label_prefix, nop_count
    .balign 32
.L\label_prefix\():
    /* Set Compare far away (0x05000000) to clear IP7 and avoid match */
    lui   $t0, 0x0500
    mtc0  $t0, $11
    nop
    nop
    nop

    lui   $s4, 0x1000               /* OLD = 0x10000000 */
    lui   $s5, 0x2000               /* NEW = 0x20000000 */
    ori   $t7, $zero, 2             /* pass 0 warmup, pass 1 measured */
30:
    /* Even/odd Count half-cycle alignment */
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, 31f
    nop
    nop
31:
    mtc0  $s4, $9                   /* Count = OLD (0x10000000) */
    nop
    nop
    nop
    nop
    mtc0  $s5, $9                   /* Count = NEW (0x20000000) */
.rept \nop_count
    nop
.endr
    mfc0  $t4, $9                   /* imm_read after N NOPs */
    nop
    nop
    nop
    nop
    mfc0  $t5, $9                   /* settled_read after 4 more NOPs */
    addiu $t7, $t7, -1
    bne   $t7, $zero, 30b
    nop

    sw    $t4, 0x00($s0)            /* w0: imm_read */
    sw    $t5, 0x04($s0)            /* w1: settled_read */
    sw    $s5, 0x08($s0)            /* w2: NEW (0x20000000) */
    sw    $s4, 0x0C($s0)            /* w3: OLD (0x10000000) */
    jal   .Lclear_ip7
    nop
    j     .Lnext_tc_return
    nop
.endm

.Lcase_1002:
    beq   $s2, $zero, .Lt02_n0
    nop
    ori   $t0, $zero, 1
    beq   $s2, $t0, .Lt02_n1
    nop
    ori   $t0, $zero, 2
    beq   $s2, $t0, .Lt02_n2
    nop
    ori   $t0, $zero, 3
    beq   $s2, $t0, .Lt02_n3
    nop
    ori   $t0, $zero, 4
    beq   $s2, $t0, .Lt02_eq_direct
    nop
    j     .Lt02_eq_minus1
    nop

    COUNT_WRITE_HAZARD_KERNEL t02_n0, 0
    COUNT_WRITE_HAZARD_KERNEL t02_n1, 1
    COUNT_WRITE_HAZARD_KERNEL t02_n2, 2
    COUNT_WRITE_HAZARD_KERNEL t02_n3, 3

    /* 1002.4: MTC0 Count = Compare (0x30000000) directly -> does Cause.IP7 latch? */
    .balign 32
.Lt02_eq_direct:
    lui   $s4, 0x1000               /* safe Count = 0x10000000 */
    lui   $s5, 0x3000               /* target Compare = 0x30000000 */
    ori   $t7, $zero, 2             /* 2-pass warmup */
40:
    mtc0  $s4, $9                   /* Count = 0x10000000 */
    nop
    nop
    nop
    nop
    mtc0  $s5, $11                  /* Compare = 0x30000000 (clears IP7!) */
    nop
    nop
    nop
    nop
    mfc0  $t6, $13                  /* cause_before (IP7 must be 0) */
    mfc0  $t0, $9                   /* phase align */
    mfc0  $t1, $9
    beq   $t0, $t1, 41f
    nop
    nop
41:
    mtc0  $s5, $9                   /* Count = 0x30000000 == Compare directly! */
    mfc0  $t2, $13                  /* cause_0nop */
    nop
    nop
    nop
    nop
    mfc0  $t3, $13                  /* cause_4nop */
    mfc0  $t4, $9                   /* count_after */
    nop
    nop
    nop
    nop
    mfc0  $t5, $13                  /* cause_8nop */
    addiu $t7, $t7, -1
    bne   $t7, $zero, 40b
    nop

    sw    $t6, 0x00($s0)            /* w0: cause_before */
    sw    $t2, 0x04($s0)            /* w1: cause_0nop */
    sw    $t3, 0x08($s0)            /* w2: cause_4nop */
    sw    $t5, 0x0C($s0)            /* w3: cause_8nop */
    sw    $t4, 0x10($s0)            /* w4: count_after */
    sw    $s5, 0x14($s0)            /* w5: written_count (0x30000000) */
    jal   .Lclear_ip7
    nop
    j     .Lnext_tc_return
    nop

    /* 1002.5: Control — MTC0 Count = Compare - 1 (0x2FFFFFFF), natural tick into Compare */
    .balign 32
.Lt02_eq_minus1:
    lui   $s4, 0x1000               /* safe Count = 0x10000000 */
    lui   $s5, 0x3000               /* target Compare = 0x30000000 */
    addiu $s6, $s5, -1              /* Compare - 1 = 0x2FFFFFFF */
    ori   $t7, $zero, 2             /* 2-pass warmup */
42:
    mtc0  $s4, $9
    nop
    nop
    nop
    nop
    mtc0  $s5, $11                  /* Compare = 0x30000000 (clears IP7!) */
    nop
    nop
    nop
    nop
    mfc0  $t6, $13                  /* cause_before */
    mfc0  $t0, $9                   /* phase align */
    mfc0  $t1, $9
    beq   $t0, $t1, 43f
    nop
    nop
43:
    mtc0  $s6, $9                   /* Count = 0x2FFFFFFF == Compare - 1 */
    mfc0  $t2, $13                  /* cause_0nop */
    nop
    nop
    nop
    nop
    mfc0  $t3, $13                  /* cause_4nop */
    nop
    nop
    nop
    nop
    nop
    nop
    nop
    nop
    mfc0  $t5, $13                  /* cause_12nop */
    mfc0  $t4, $9                   /* count_after */
    addiu $t7, $t7, -1
    bne   $t7, $zero, 42b
    nop

    sw    $t6, 0x00($s0)            /* w0: cause_before */
    sw    $t2, 0x04($s0)            /* w1: cause_0nop */
    sw    $t3, 0x08($s0)            /* w2: cause_4nop */
    sw    $t5, 0x0C($s0)            /* w3: cause_12nop */
    sw    $t4, 0x10($s0)            /* w4: count_after */
    sw    $s6, 0x14($s0)            /* w5: written_count (0x2FFFFFFF) */
    jal   .Lclear_ip7
    nop
    j     .Lnext_tc_return
    nop

/* =========================================================================
 * T03 (1003): timer_half_cycle_phase
 *   arg0 = 0..3: back-to-back MFC0 Count pairs across 0/1/2/3 NOPs in BOTH
 *                Phase A (0 lead NOPs) and Phase B (1 lead NOP) after alignment
 *   arg0 = 4:    MFC0 Count before taken branch -> MFC0 Count IN delay slot (Phase A & B)
 *   arg0 = 5:    MFC0 Count IN taken branch delay slot -> MFC0 Count AT target (Phase A & B)
 * ========================================================================= */
.macro HALF_CYCLE_PAIR_KERNEL label_prefix, nop_count
    .balign 32
.L\label_prefix\():
    jal   .Lclear_ip7
    nop

    /* Phase A (0 extra leading NOPs after alignment) */
    ori   $t7, $zero, 2
50:
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, 51f
    nop
    nop
51:
    mfc0  $t2, $9
.rept \nop_count
    nop
.endr
    mfc0  $t3, $9
    addiu $t7, $t7, -1
    bne   $t7, $zero, 50b
    nop
    subu  $s4, $t3, $t2             /* delta_phase_a */

    /* Phase B (1 extra leading NOP after alignment) */
    ori   $t7, $zero, 2
52:
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, 53f
    nop
    nop
53:
    nop                             /* shift half-cycle phase by 1 PClock */
    mfc0  $t2, $9
.rept \nop_count
    nop
.endr
    mfc0  $t3, $9
    addiu $t7, $t7, -1
    bne   $t7, $zero, 52b
    nop
    subu  $s5, $t3, $t2             /* delta_phase_b */

    sw    $s4, 0x00($s0)            /* w0: delta_phase_a */
    sw    $s5, 0x04($s0)            /* w1: delta_phase_b */
    j     .Lnext_tc_return
    nop
.endm

.Lcase_1003:
    beq   $s2, $zero, .Lt03_n0
    nop
    ori   $t0, $zero, 1
    beq   $s2, $t0, .Lt03_n1
    nop
    ori   $t0, $zero, 2
    beq   $s2, $t0, .Lt03_n2
    nop
    ori   $t0, $zero, 3
    beq   $s2, $t0, .Lt03_n3
    nop
    ori   $t0, $zero, 4
    beq   $s2, $t0, .Lt03_pre_to_ds
    nop
    j     .Lt03_ds_to_target
    nop

    HALF_CYCLE_PAIR_KERNEL t03_n0, 0
    HALF_CYCLE_PAIR_KERNEL t03_n1, 1
    HALF_CYCLE_PAIR_KERNEL t03_n2, 2
    HALF_CYCLE_PAIR_KERNEL t03_n3, 3

    /* 1003.4: mfc0 Count before taken branch -> mfc0 Count INSIDE delay slot */
    .balign 32
.Lt03_pre_to_ds:
    jal   .Lclear_ip7
    nop

    /* Phase A */
    ori   $t7, $zero, 2
54:
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, 55f
    nop
    nop
55:
    mfc0  $t2, $9
    beq   $zero, $zero, 56f
    mfc0  $t3, $9                   /* MFC0 Count INSIDE taken branch delay slot */
56:
    addiu $t7, $t7, -1
    bne   $t7, $zero, 54b
    nop
    subu  $s4, $t3, $t2

    /* Phase B */
    ori   $t7, $zero, 2
57:
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, 58f
    nop
    nop
58:
    nop
    mfc0  $t2, $9
    beq   $zero, $zero, 59f
    mfc0  $t3, $9                   /* MFC0 Count INSIDE taken branch delay slot */
59:
    addiu $t7, $t7, -1
    bne   $t7, $zero, 57b
    nop
    subu  $s5, $t3, $t2

    sw    $s4, 0x00($s0)            /* w0: delta_phase_a */
    sw    $s5, 0x04($s0)            /* w1: delta_phase_b */
    j     .Lnext_tc_return
    nop

    /* 1003.5: mfc0 Count INSIDE taken branch delay slot -> mfc0 Count AT target */
    .balign 32
.Lt03_ds_to_target:
    jal   .Lclear_ip7
    nop

    /* Phase A */
    ori   $t7, $zero, 2
60:
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, 61f
    nop
    nop
61:
    beq   $zero, $zero, 62f
    mfc0  $t2, $9                   /* MFC0 Count INSIDE taken branch delay slot */
    nop
62:
    mfc0  $t3, $9                   /* MFC0 Count AT branch target */
    addiu $t7, $t7, -1
    bne   $t7, $zero, 60b
    nop
    subu  $s4, $t3, $t2

    /* Phase B */
    ori   $t7, $zero, 2
63:
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, 64f
    nop
    nop
64:
    nop
    beq   $zero, $zero, 65f
    mfc0  $t2, $9                   /* MFC0 Count INSIDE taken branch delay slot */
    nop
65:
    mfc0  $t3, $9                   /* MFC0 Count AT branch target */
    addiu $t7, $t7, -1
    bne   $t7, $zero, 63b
    nop
    subu  $s5, $t3, $t2

    sw    $s4, 0x00($s0)            /* w0: delta_phase_a */
    sw    $s5, 0x04($s0)            /* w1: delta_phase_b */
    j     .Lnext_tc_return
    nop

/* =========================================================================
 * T04 (1004): cop2_swc2_word_lane — H2 silicon word-lane tie-breaker
 *   CU2=1, DMTC2 = 0xFEDCBA98_76543210, sentinel = 0xDEADBEEF_CAFEBABE at 0xA03F_D000
 *   arg0 == 0: SWC2 $9, 0($a0) (0xE8890000)
 *   arg0 == 1: SWC2 $9, 4($a0) (0xE8890004)
 * ========================================================================= */
    .balign 32
.Lcase_1004:
    jal   .Linit_buffers
    nop
    lui   $a0, 0xFEDC
    ori   $a0, $a0, 0xBA98
    lui   $a1, 0x7654
    ori   $a1, $a1, 0x3210
    jal   .Lpreload_cop2_val        /* sets CU2=1 and DMTC2 $9 = 0xFEDCBA98_76543210 */
    nop

    la    $t8, .Lt04_rec
    jal   .Larm_excdiag
    nop

    lui   $a0, COP2BUF_HI
    ori   $a0, $a0, COP2BUF_LO

    bne   $s2, $zero, .Lt04_off4
    nop
    lui   $s4, 0xE889               /* opcode = 0xE8890000 */
    .word 0xE8890000                /* SWC2 $9, 0($a0) */
    nop
    j     .Lt04_rec
    nop
.Lt04_off4:
    lui   $s4, 0xE889
    ori   $s4, $s4, 0x0004          /* opcode = 0xE8890004 */
    .word 0xE8890004                /* SWC2 $9, 4($a0) */
    nop
.Lt04_rec:
    lui   $t0, EXCDIAG_HI
    ori   $t0, $t0, EXCDIAG_LO
    lw    $t1, 0x0C($t0)            /* first_cause */
    sw    $t1, 0x00($s0)
    lw    $t1, 0x10($t0)            /* first_epc */
    sw    $t1, 0x04($s0)
    lw    $t1, 0x00($t0)            /* exc_count */
    sw    $t1, 0x08($s0)

    jal   .Lcheck_sentinel_changed
    nop
    sw    $v0, 0x0C($s0)            /* w3: sentinel_changed */

    lui   $t0, COP2BUF_HI
    ori   $t0, $t0, COP2BUF_LO
    lw    $t1, 0x00($t0)            /* mem_after_hi (0xA03F_D000) */
    lw    $t2, 0x04($t0)            /* mem_after_lo (0xA03F_D004) */
    sw    $t1, 0x10($s0)            /* w4: mem_after_hi */
    sw    $t2, 0x14($s0)            /* w5: mem_after_lo */
    sw    $s4, 0x18($s0)            /* w6: opcode_word */
    j     .Lnext_tc_return
    nop

/* =========================================================================
 * T05 (1005): cop2_lwc2_cross_reg
 *   CU2=1, source at 0xA03F_D020 = [0xFEDCBA98, 0x76543210],
 *   COP2 latch preloaded to 0xA5A5A5A5_5A5A5A5A before each subtest:
 *   arg0 == 0: LWC2 $9, 0($a0) -> DMFC2 $t0, $9 vs DMFC2 $t1, $10
 *   arg0 == 1: LWC2 $9, 4($a0) -> DMFC2 $t0, $9
 *   arg0 == 2: LWC2 $9, 0($a0) -> SDC2 $10, 0($a1) into 0xA03F_D000
 * ========================================================================= */
    .balign 32
.Lcase_1005:
    jal   .Linit_buffers
    nop
    lui   $a0, 0xA5A5
    ori   $a0, $a0, 0xA5A5
    lui   $a1, 0x5A5A
    ori   $a1, $a1, 0x5A5A
    jal   .Lpreload_cop2_val        /* sets CU2=1 and DMTC2 $9 = 0xA5A5A5A5_5A5A5A5A */
    nop

    ori   $s4, $zero, 0             /* r9_hi */
    ori   $s5, $zero, 0             /* r9_lo */
    ori   $s6, $zero, 0             /* r10_hi */
    ori   $s7, $zero, 0             /* r10_lo */

    beq   $s2, $zero, .Lt05_sub0
    nop
    ori   $t0, $zero, 1
    beq   $s2, $t0, .Lt05_sub1
    nop
    j     .Lt05_sub2
    nop

    /* 1005.0: LWC2 $9, 0($a0) -> DMFC2 $t0, $9 vs DMFC2 $t1, $10 */
.Lt05_sub0:
    la    $t8, .Lt05_sub0_done
    jal   .Larm_excdiag
    nop
    lui   $a0, COP2BUF_HI
    ori   $a0, $a0, COP2BUF_LO + 0x20
    .word 0xC8890000                /* LWC2 $9, 0($a0) */
    nop
    .word 0x48284800                /* DMFC2 $t0, $9 */
    nop
    dsrl32 $s4, $t0, 0              /* r9_hi */
    sll   $s5, $t0, 0               /* r9_lo */
    .word 0x48295000                /* DMFC2 $t1, $10 */
    nop
    dsrl32 $s6, $t1, 0              /* r10_hi */
    sll   $s7, $t1, 0               /* r10_lo */
.Lt05_sub0_done:
    lui   $t0, EXCDIAG_HI
    ori   $t0, $t0, EXCDIAG_LO
    lw    $t1, 0x0C($t0)            /* first_cause */
    sw    $t1, 0x00($s0)
    lw    $t1, 0x00($t0)            /* exc_count */
    sw    $t1, 0x04($s0)
    sw    $s4, 0x08($s0)            /* w2: r9_hi */
    sw    $s5, 0x0C($s0)            /* w3: r9_lo */
    sw    $s6, 0x10($s0)            /* w4: r10_hi */
    sw    $s7, 0x14($s0)            /* w5: r10_lo */
    j     .Lnext_tc_return
    nop

    /* 1005.1: LWC2 $9, 4($a0) -> DMFC2 $t0, $9 */
.Lt05_sub1:
    la    $t8, .Lt05_sub1_done
    jal   .Larm_excdiag
    nop
    lui   $a0, COP2BUF_HI
    ori   $a0, $a0, COP2BUF_LO + 0x20
    .word 0xC8890004                /* LWC2 $9, 4($a0) */
    nop
    .word 0x48284800                /* DMFC2 $t0, $9 */
    nop
    dsrl32 $s4, $t0, 0              /* r9_hi */
    sll   $s5, $t0, 0               /* r9_lo */
.Lt05_sub1_done:
    lui   $t0, EXCDIAG_HI
    ori   $t0, $t0, EXCDIAG_LO
    lw    $t1, 0x0C($t0)            /* first_cause */
    sw    $t1, 0x00($s0)
    lw    $t1, 0x00($t0)            /* exc_count */
    sw    $t1, 0x04($s0)
    sw    $s4, 0x08($s0)            /* w2: r9_hi */
    sw    $s5, 0x0C($s0)            /* w3: r9_lo */
    j     .Lnext_tc_return
    nop

    /* 1005.2: LWC2 $9, 0($a0) -> SDC2 $10, 0($a1) */
.Lt05_sub2:
    la    $t8, .Lt05_sub2_done
    jal   .Larm_excdiag
    nop
    lui   $a0, COP2BUF_HI
    ori   $a0, $a0, COP2BUF_LO + 0x20
    lui   $a1, COP2BUF_HI
    ori   $a1, $a1, COP2BUF_LO
.Lt05_sub2_lwc2_pc:
    .word 0xC8890000                /* LWC2 $9, 0($a0) */
    nop
.Lt05_sub2_sdc2_pc:
    .word 0xF8AA0000                /* SDC2 $10, 0($a1) */
    nop
.Lt05_sub2_done:
    lui   $t0, EXCDIAG_HI
    ori   $t0, $t0, EXCDIAG_LO
    lw    $t1, 0x0C($t0)            /* first_cause */
    sw    $t1, 0x00($s0)
    lw    $t1, 0x10($t0)            /* first_epc */
    sw    $t1, 0x04($s0)
    lw    $t1, 0x00($t0)            /* exc_count */
    sw    $t1, 0x08($s0)

    jal   .Lcheck_sentinel_changed
    nop
    sw    $v0, 0x0C($s0)            /* w3: sentinel_changed */

    lui   $t0, COP2BUF_HI
    ori   $t0, $t0, COP2BUF_LO
    lw    $t1, 0x00($t0)            /* mem_after_hi */
    lw    $t2, 0x04($t0)            /* mem_after_lo */
    sw    $t1, 0x10($s0)            /* w4: mem_after_hi */
    sw    $t2, 0x14($s0)            /* w5: mem_after_lo */
    la    $t1, .Lt05_sub2_lwc2_pc
    sw    $t1, 0x18($s0)            /* w6: lwc2_pc */
    la    $t1, .Lt05_sub2_sdc2_pc
    sw    $t1, 0x1C($s0)            /* w7: sdc2_pc */
    j     .Lnext_tc_return
    nop

/* =========================================================================
 * T06 (1006): cop2_unaligned_matrix
 *   Fresh BadVAddr sentinel = 0xA03F_D082 seeded before EVERY subtest via
 *   unaligned LW $t0, 2(0xA03F_D080), then tested at 0xA03F_D000 + {2,4}:
 *   arg0 == 0: LWC2 $9, 2($a0) (0xC8890002), CU2=1
 *   arg0 == 1: SWC2 $9, 2($a0) (0xE8890002), CU2=1
 *   arg0 == 2: LDC2 $9, 4($a0) (0xD8890004), CU2=1
 *   arg0 == 3: SDC2 $9, 4($a0) (0xF8890004), CU2=1
 *   arg0 == 4: SDC2 $9, 4($a0) (0xF8890004), CU2=0
 * ========================================================================= */
    .balign 32
.Lcase_1006:
    jal   .Linit_buffers
    nop
    lui   $a0, 0xFEDC
    ori   $a0, $a0, 0xBA98
    lui   $a1, 0x7654
    ori   $a1, $a1, 0x3210
    jal   .Lpreload_cop2_val        /* preload COP2 latch before seeding BadVAddr */
    nop

    /* Seed fresh BadVAddr sentinel = 0xA03F_D082 via unaligned LW control */
    jal   .Lseed_badvaddr_sentinel
    nop
    move  $s4, $v0                  /* $s4 = badvaddr_pre (expect 0xA03F_D082) */

    /* Select Status: CU2=0 for arg0 == 4, CU2=1 for arg0 == 0..3 */
    ori   $t0, $zero, 4
    beq   $s2, $t0, .Lt06_cu2_off
    nop
    lui   $t0, 0x7400               /* CU2 = 1 */
    j     .Lt06_set_status
    nop
.Lt06_cu2_off:
    lui   $t0, 0x3400               /* CU2 = 0 */
.Lt06_set_status:
    mtc0  $t0, $12
    nop
    nop
    nop

    la    $t8, .Lt06_rec
    jal   .Larm_excdiag
    nop

    lui   $a0, COP2BUF_HI
    ori   $a0, $a0, COP2BUF_LO      /* $a0 = 0xA03F_D000 */

    beq   $s2, $zero, .Lt06_lwc2_p2
    nop
    ori   $t0, $zero, 1
    beq   $s2, $t0, .Lt06_swc2_p2
    nop
    ori   $t0, $zero, 2
    beq   $s2, $t0, .Lt06_ldc2_p4
    nop
    ori   $t0, $zero, 3
    beq   $s2, $t0, .Lt06_sdc2_p4_on
    nop
    j     .Lt06_sdc2_p4_off
    nop

.Lt06_lwc2_p2:
    .word 0xC8890002                /* LWC2 $9, 2($a0), CU2=1 */
    nop
    j     .Lt06_rec
    nop
.Lt06_swc2_p2:
    .word 0xE8890002                /* SWC2 $9, 2($a0), CU2=1 */
    nop
    j     .Lt06_rec
    nop
.Lt06_ldc2_p4:
    .word 0xD8890004                /* LDC2 $9, 4($a0), CU2=1 */
    nop
    j     .Lt06_rec
    nop
.Lt06_sdc2_p4_on:
    .word 0xF8890004                /* SDC2 $9, 4($a0), CU2=1 */
    nop
    j     .Lt06_rec
    nop
.Lt06_sdc2_p4_off:
    .word 0xF8890004                /* SDC2 $9, 4($a0), CU2=0 */
    nop

.Lt06_rec:
    mfc0  $s5, $8                   /* live BadVAddr in case exc_count == 0 */
    nop

    lui   $t0, EXCDIAG_HI
    ori   $t0, $t0, EXCDIAG_LO
    lw    $t1, 0x0C($t0)            /* first_cause */
    sw    $t1, 0x00($s0)
    lw    $t1, 0x10($t0)            /* first_epc */
    sw    $t1, 0x04($s0)
    lw    $t2, 0x00($t0)            /* exc_count */
    sw    $t2, 0x08($s0)

    /* Use first_badvaddr when trapped, else live BadVAddr */
    beq   $t2, $zero, .Lt06_use_live_bv
    nop
    lw    $s5, 0x18($t0)            /* first_badvaddr */
.Lt06_use_live_bv:
    sw    $s5, 0x10($s0)            /* w4: observed badvaddr */
    sw    $s4, 0x14($s0)            /* w5: badvaddr_pre sentinel */

    jal   .Lcheck_sentinel_changed
    nop
    sw    $v0, 0x0C($s0)            /* w3: sentinel_changed */
    j     .Lnext_tc_return
    nop

/* =========================================================================
 * T07 (1007): cop2_reserved_ce_field
 *   Undefined COP2 opcodes with CU2=1:
 *   arg0 == 0: DCFC2       (0x48684800)
 *   arg0 == 1: DCTC2       (0x48E84800)
 *   arg0 == 2: COP2 rs=0x8 (0x49000000)
 * ========================================================================= */
    .balign 32
.Lcase_1007:
    lui   $t0, 0x7400               /* CU0=1, CU1=1, CU2=1, FR=1 */
    mtc0  $t0, $12
    nop
    nop
    nop

    la    $t8, .Lt07_rec
    jal   .Larm_excdiag
    nop

    lui   $t0, 0x1234
    ori   $t0, $t0, 0x5678          /* deterministic $t0 input */

    beq   $s2, $zero, .Lt07_dcfc2
    nop
    ori   $t1, $zero, 1
    beq   $s2, $t1, .Lt07_dctc2
    nop
    j     .Lt07_rs08
    nop

.Lt07_dcfc2:
    lui   $s4, 0x4868
    ori   $s4, $s4, 0x4800          /* opcode = 0x48684800 */
    la    $s5, .Lt07_dcfc2_pc
.Lt07_dcfc2_pc:
    .word 0x48684800                /* DCFC2 $t0, $9 */
    nop
    nop
    j     .Lt07_rec
    nop

.Lt07_dctc2:
    lui   $s4, 0x48E8
    ori   $s4, $s4, 0x4800          /* opcode = 0x48E84800 */
    la    $s5, .Lt07_dctc2_pc
.Lt07_dctc2_pc:
    .word 0x48E84800                /* DCTC2 $t0, $9 */
    nop
    nop
    j     .Lt07_rec
    nop

.Lt07_rs08:
    lui   $s4, 0x4900               /* opcode = 0x49000000 */
    la    $s5, .Lt07_rs08_pc
.Lt07_rs08_pc:
    .word 0x49000000                /* COP2 rs=0x08 (BC2F +0) */
    nop
    nop

.Lt07_rec:
    lui   $t0, EXCDIAG_HI
    ori   $t0, $t0, EXCDIAG_LO
    lw    $t1, 0x0C($t0)            /* first_cause */
    sw    $t1, 0x00($s0)
    lw    $t1, 0x10($t0)            /* first_epc */
    sw    $t1, 0x04($s0)
    lw    $t1, 0x00($t0)            /* exc_count */
    sw    $t1, 0x08($s0)
    sw    $s5, 0x0C($s0)            /* w3: expected insn_pc */
    sw    $s4, 0x10($s0)            /* w4: opcode_word */
    j     .Lnext_tc_return
    nop
