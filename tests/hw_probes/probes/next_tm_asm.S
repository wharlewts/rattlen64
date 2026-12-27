/*
 * Handwritten MIPS III assembly kernels for Batch C (T12-T17) VR4300i & RCP
 * timing / interlock / cache-op / exception-latency hardware differential probes
 * (`next_tm.z64` and `next_tm-silent.z64`).
 *
 * Strictly `.section .text.probe_asm, "ax"`, `.set noreorder`, `.set noat`,
 * `.set mips3`. Assembled once and linked byte-identically into both normal
 * and `-silent` builds.
 *
 * Hardware references:
 *   - NEC VR4300 User's Manual (U10504EJ7V0UMJ1) §2.4, §5.3.9, §6, §11
 *   - https://n64brew.dev/wiki/VR4300
 *   - https://n64brew.dev/wiki/Reality_Display_Processor (DPC_CLOCK 0x0410_0010)
 *   - https://n64brew.dev/wiki/Reality_Signal_Processor (SP_STATUS 0x0404_0010)
 *   - `thelemmy/nemu64-test` PR #26 (CACHE ops), PR #27 (Load Miss / Uncached),
 *     PR #28 (Timing: Exceptions)
 *
 * Calling convention (o32):
 *   void probe_tm_case(TmObs *out, uint32_t case_id, uint32_t param);
 *
 * TmObs layout (4 x u32 = 16 bytes):
 *   +0x00 val0  (primary Count delta / entry_delta / dpc_delta / write_ignored)
 *   +0x04 val1  (overhead / roundtrip_delta / count_delta / timed_out)
 *   +0x08 val2  (architectural witness / first_cause / cache_op / sp_status)
 *   +0x0C val3  (extra: exc_count / dmem_witness / 0)
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3

    .globl probe_tm_case

    /* Use the cached alias for both arming and handling. Clearing all
     * 16 words warms the four lines before the measured exception. */
    .globl probe_excdiag_hi
    .equ EXCDIAG_HI,     0x803F
    .equ probe_excdiag_hi, EXCDIAG_HI
    .equ EXCDIAG_LO,     0xE800
    .equ MAX_EXC_LIM,    4
    .equ BUF_K0_HI,      0x8022
    .equ BUF_K1_HI,      0xA022
    .equ DPC_REG_HI,     0xA410
    .equ SP_DMEM_HI,     0xA400
    .equ SP_REG_HI,      0xA404
    .equ SP_PC_HI,       0xA408
    .equ SP_STATUS_HALT, 0x00AE
    .equ SP_STATUS_RUN,  0x00AD

/* =========================================================================
 * Entry dispatcher (placed FIRST in .text.probe_asm so the entire section
 * is audited under symbol `probe_tm_case`).
 * ========================================================================= */
    .balign 32
probe_tm_case:
    addiu $sp, $sp, -32
    sw    $ra, 28($sp)
    sw    $s0, 24($sp)
    sw    $s1, 20($sp)
    sw    $s2, 16($sp)
    sw    $s3, 12($sp)
    sw    $s4, 8($sp)
    sw    $s5, 4($sp)
    sw    $s6, 0($sp)

    move  $s0, $a0                  /* $s0 = TmObs *out */
    move  $s1, $a1                  /* $s1 = case_id */
    move  $s2, $a2                  /* $s2 = param */

    sw    $zero, 0x00($s0)
    sw    $zero, 0x04($s0)
    sw    $zero, 0x08($s0)
    sw    $zero, 0x0C($s0)

    /* Ensure canonical Status (CU0=1, CU1=1, FR=1) and FCSR=0 */
    lui   $t0, 0x3400
    mtc0  $t0, $12
    nop
    nop
    nop
    nop
    ctc1  $zero, $31
    nop
    nop

    /* Keep Cause.IP7 clear throughout timing tests */
    mfc0  $t0, $9
    lui   $t1, 0x0001
    subu  $t0, $t0, $t1
    mtc0  $t0, $11
    nop
    nop

    ori   $t0, $zero, 1081
    beq   $s1, $t0, .Lcase_1081
    nop
    ori   $t0, $zero, 1012
    beq   $s1, $t0, .Lcase_1012
    nop
    ori   $t0, $zero, 1013
    beq   $s1, $t0, .Lcase_1013
    nop
    ori   $t0, $zero, 1014
    beq   $s1, $t0, .Lcase_1014
    nop
    ori   $t0, $zero, 1015
    beq   $s1, $t0, .Lcase_1015
    nop
    ori   $t0, $zero, 1016
    beq   $s1, $t0, .Lcase_1016
    nop
    ori   $t0, $zero, 1017
    beq   $s1, $t0, .Lcase_1017
    nop

.Ltm_return:
    /* Restore canonical Status = 0x3400_0000 and FCSR = 0 */
    lui   $t0, 0x3400
    mtc0  $t0, $12
    nop
    nop
    nop
    nop
    ctc1  $zero, $31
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
 * Helper: measure warm back-to-back `mfc0 $t2,$9; mfc0 $t3,$9` overhead -> $v0
 * Clobbers: $t0, $t1, $t2, $t3, $t8
 * ========================================================================= */
    .balign 32
.Lmeasure_overhead:
    ori   $t8, $zero, 2             /* pass 0 warmup, pass 1 measured */
.Lovh_pass:
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, .Lovh_aligned
    nop
    nop
    .balign 32
.Lovh_aligned:
    mfc0  $t2, $9
    mfc0  $t3, $9
    addiu $t8, $t8, -1
    bne   $t8, $zero, .Lovh_pass
    nop
    jr    $ra
    subu  $v0, $t3, $t2

/* =========================================================================
 * Helper: reset ExcDiag (0x803F_E800) and arm max_exc=4, recovery_pc=$t8
 * Clobbers: $t0, $t1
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

/* =========================================================================
 * Case 1081 (Preflight, expected): Count strictly advances across 8x NOP
 *   val0 = warm Count delta, val1 = warm mfc0 overhead
 * ========================================================================= */
    .balign 32
.Lcase_1081:
    jal   .Lmeasure_overhead
    nop
    move  $s4, $v0

    ori   $s3, $zero, 2             /* 2-pass warmup */
.L1081_pass:
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, .L1081_hot
    nop
    nop
    .balign 32
.L1081_hot:
    mfc0  $t2, $9
    sll   $zero, $zero, 0
    sll   $zero, $zero, 0
    sll   $zero, $zero, 0
    sll   $zero, $zero, 0
    sll   $zero, $zero, 0
    sll   $zero, $zero, 0
    sll   $zero, $zero, 0
    sll   $zero, $zero, 0
    mfc0  $t3, $9

    addiu $s3, $s3, -1
    bne   $s3, $zero, .L1081_pass
    nop

    subu  $t0, $t3, $t2
    sw    $t0, 0x00($s0)            /* val0 = delta */
    sw    $s4, 0x04($s0)            /* val1 = overhead */
    j     .Ltm_return
    nop

/* =========================================================================
 * Case 1012 (T12): Exception Entry & ERET Roundtrip Latency (PR #28)
 *   param 0: SYSCALL (ExcCode=8)
 *   param 1: BREAK   (ExcCode=9)
 *   param 2: RI      (ExcCode=10, COP3 0x4C000000)
 *   param 3: CpU     (ExcCode=11, CU1=0 MFC1 0x44080000)
 *   param 4: AdEL    (ExcCode=4, unaligned LW +2 at 0x8022_0002)
 *   2-pass I-cache warmup warms faulting line, vector 0x8000_0180,
 *   probe_exc_handler, and recovery line before pass 1 measurement.
 *   val0 = entry_delta (first_count - start_count)
 *   val1 = roundtrip_delta (end_count - start_count)
 *   val2 = first_cause (raw)
 *   val3 = exc_count
 * ========================================================================= */
.macro TM_EXC_KERNEL idx, status_hi, fault_word, is_adel
    .balign 32
.L1012_k_\idx:
    ori   $s3, $zero, 2             /* pass 0 warmup, pass 1 measured */
.L1012_pass_\idx:
    la    $t8, .L1012_rec_\idx
    jal   .Larm_excdiag
    nop

    lui   $t0, \status_hi
    mtc0  $t0, $12                  /* Status */
    nop
    nop
    nop
    nop

    .if \is_adel
    lui   $t5, BUF_K0_HI            /* $t5 = 0x8022_0000 */
    .endif

    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, .L1012_hot_\idx
    nop
    nop
.L1012_hot_\idx:
    /* Both paths must execute the same alignment padding. The branch
     * skips exactly one NOP to align the starting half of Count. */
    .balign 32
    mfc0  $t2, $9                   /* start_count (preserved by exc_handler) */
    .if \is_adel
    lw    $t4, 2($t5)               /* AdEL: unaligned LW +2 */
    .else
    .word \fault_word
    .endif
    nop                             /* skipped on exception */
.L1012_rec_\idx:
    mfc0  $t3, $9                   /* end_count after ERET */

    addiu $s3, $s3, -1
    bne   $s3, $zero, .L1012_pass_\idx
    nop

    /* Restore canonical Status immediately */
    lui   $t0, 0x3400
    mtc0  $t0, $12
    nop
    nop
    nop
    nop

    /* Read ExcDiag: first_count (+0x1C), first_cause (+0x0C), exc_count (+0x00) */
    lui   $t0, EXCDIAG_HI
    ori   $t0, $t0, EXCDIAG_LO
    lw    $t4, 0x1C($t0)            /* first_count */
    lw    $t5, 0x0C($t0)            /* first_cause */
    lw    $t6, 0x00($t0)            /* exc_count */

    subu  $t7, $t4, $t2             /* entry_delta = first_count - start_count */
    subu  $t8, $t3, $t2             /* roundtrip_delta = end_count - start_count */

    sw    $t7, 0x00($s0)            /* val0 = entry_delta */
    sw    $t8, 0x04($s0)            /* val1 = roundtrip_delta */
    sw    $t5, 0x08($s0)            /* val2 = first_cause */
    sw    $t6, 0x0C($s0)            /* val3 = exc_count */
    j     .Ltm_return
    nop
.endm

.Lcase_1012:
    beq   $s2, $zero, .L1012_k_0
    nop
    ori   $t0, $zero, 1
    beq   $s2, $t0, .L1012_k_1
    nop
    ori   $t0, $zero, 2
    beq   $s2, $t0, .L1012_k_2
    nop
    ori   $t0, $zero, 3
    beq   $s2, $t0, .L1012_k_3
    nop
    j     .L1012_k_4
    nop

    TM_EXC_KERNEL 0, 0x3400, 0x0000000C, 0   /* SYSCALL */
    TM_EXC_KERNEL 1, 0x3400, 0x0000000D, 0   /* BREAK */
    TM_EXC_KERNEL 2, 0x3400, 0x4C000000, 0   /* RI (COP3) */
    TM_EXC_KERNEL 3, 0x1400, 0x44080000, 0   /* CpU (CU1=0 MFC1 $t0,$f0) */
    TM_EXC_KERNEL 4, 0x3400, 0x00000000, 1   /* AdEL (LW +2) */

/* =========================================================================
 * Case 1013 (T13): CACHE Instruction Timing (PR #26)
 *   Target: 32B-aligned buffer at 0x8022_0000 (I-cache set 0, D-cache set 0;
 *   strictly disjoint from .text.probe_asm starting at 0x8000_0690 set 0x34).
 *   D-cache ops (param 0..6):
 *     0: 0x01 Index_WB_Inval_D      (pre: dirty)
 *     1: 0x05 Index_Load_Tag_D      (pre: clean hit)
 *     2: 0x09 Index_Store_Tag_D     (pre: TagLo=0)
 *     3: 0x0D Create_Dirty_Excl_D   (pre: invalid)
 *     4: 0x11 Hit_Inval_D           (pre: clean hit)
 *     5: 0x15 Hit_WB_Inval_D        (pre: dirty hit)
 *     6: 0x19 Hit_WB_D              (pre: dirty hit)
 *   I-cache ops (param 7..11):
 *     7: 0x00 Index_Inval_I         (pre: loaded via jalr)
 *     8: 0x04 Index_Load_Tag_I      (pre: loaded via jalr)
 *     9: 0x08 Index_Store_Tag_I     (pre: TagLo=0)
 *    10: 0x10 Hit_Inval_I           (pre: loaded via jalr)
 *    11: 0x18 Hit_WB_I              (pre: loaded via jalr)
 *   val0 = warm Count delta, val1 = overhead, val2 = cache_op
 * ========================================================================= */
/* pre_mode: 0=dirty_d, 1=load_d, 2=tag0, 3=inval_d */
.macro TM_DCACHE_OP_KERNEL idx, op, pre_mode
    .balign 32
.L1013_k_\idx:
    jal   .Lmeasure_overhead
    nop
    move  $s4, $v0

    lui   $t4, BUF_K0_HI            /* 0x8022_0000 */
    lui   $t5, BUF_K1_HI            /* 0xA022_0000 */
    lui   $t6, 0x5A5A
    ori   $t6, $t6, 0x1013
    cache 0x11, 0($t4)
    sw    $t6, 0($t5)               /* seed RDRAM */

    ori   $s3, $zero, 2
.L1013_pass_\idx:
    .if \pre_mode == 0
    sw    $t6, 0($t4)               /* dirty D-cache line */
    .elseif \pre_mode == 1
    lw    $t7, 0($t4)               /* valid clean D-cache line */
    .elseif \pre_mode == 2
    mtc0  $zero, $28                /* TagLo = 0 */
    nop
    nop
    .else
    cache 0x11, 0($t4)              /* invalidate D-cache line */
    nop
    .endif
    nop
    nop

    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, .L1013_hot_\idx
    nop
    nop
    .balign 32
.L1013_hot_\idx:
    mfc0  $t2, $9
    cache \op, 0($t4)
    mfc0  $t3, $9

    addiu $s3, $s3, -1
    bne   $s3, $zero, .L1013_pass_\idx
    nop

    /* Clean up D-cache line so no uninitialized/dirty line lingers */
    cache 0x11, 0($t4)
    nop

    subu  $t0, $t3, $t2
    sw    $t0, 0x00($s0)            /* val0 = delta */
    sw    $s4, 0x04($s0)            /* val1 = overhead */
    ori   $t1, $zero, \op
    sw    $t1, 0x08($s0)            /* val2 = cache_op */
    j     .Ltm_return
    nop
.endm

/* pre_mode: 0=fill_i (via jalr to 0x8022_0000), 1=tag0 */
.macro TM_ICACHE_OP_KERNEL idx, op, pre_mode
    .balign 32
.L1013_k_\idx:
    jal   .Lmeasure_overhead
    nop
    move  $s4, $v0

    lui   $t4, BUF_K0_HI            /* 0x8022_0000 */
    lui   $t5, BUF_K1_HI            /* 0xA022_0000 */
    cache 0x11, 0($t4)              /* drop any D-cache copy */

    /* Write `jr $ra; nop` stub at 0xA022_0000 */
    lui   $t6, 0x03E0
    ori   $t6, $t6, 0x0008          /* jr $ra */
    sw    $t6, 0($t5)
    sw    $zero, 4($t5)             /* nop */
    cache 0x00, 0($t4)              /* clear stale I-cache set 0 */
    nop
    nop

    ori   $s3, $zero, 2
.L1013_pass_\idx:
    .if \pre_mode == 0
    jalr  $t4                       /* fill I-cache set 0 with 0x8022_0000 */
    nop
    .else
    mtc0  $zero, $28                /* TagLo = 0 */
    nop
    nop
    .endif
    nop
    nop

    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, .L1013_hot_\idx
    nop
    nop
    .balign 32
.L1013_hot_\idx:
    mfc0  $t2, $9
    cache \op, 0($t4)
    mfc0  $t3, $9

    addiu $s3, $s3, -1
    bne   $s3, $zero, .L1013_pass_\idx
    nop

    cache 0x00, 0($t4)              /* clean I-cache set 0 */
    nop

    subu  $t0, $t3, $t2
    sw    $t0, 0x00($s0)            /* val0 = delta */
    sw    $s4, 0x04($s0)            /* val1 = overhead */
    ori   $t1, $zero, \op
    sw    $t1, 0x08($s0)            /* val2 = cache_op */
    j     .Ltm_return
    nop
.endm

.Lcase_1013:
    beq   $s2, $zero, .L1013_k_0
    nop
    ori   $t0, $zero, 1
    beq   $s2, $t0, .L1013_k_1
    nop
    ori   $t0, $zero, 2
    beq   $s2, $t0, .L1013_k_2
    nop
    ori   $t0, $zero, 3
    beq   $s2, $t0, .L1013_k_3
    nop
    ori   $t0, $zero, 4
    beq   $s2, $t0, .L1013_k_4
    nop
    ori   $t0, $zero, 5
    beq   $s2, $t0, .L1013_k_5
    nop
    ori   $t0, $zero, 6
    beq   $s2, $t0, .L1013_k_6
    nop
    ori   $t0, $zero, 7
    beq   $s2, $t0, .L1013_k_7
    nop
    ori   $t0, $zero, 8
    beq   $s2, $t0, .L1013_k_8
    nop
    ori   $t0, $zero, 9
    beq   $s2, $t0, .L1013_k_9
    nop
    ori   $t0, $zero, 10
    beq   $s2, $t0, .L1013_k_10
    nop
    j     .L1013_k_11
    nop

    TM_DCACHE_OP_KERNEL  0, 0x01, 0 /* Index_WB_Inval_D */
    TM_DCACHE_OP_KERNEL  1, 0x05, 1 /* Index_Load_Tag_D */
    TM_DCACHE_OP_KERNEL  2, 0x09, 2 /* Index_Store_Tag_D */
    TM_DCACHE_OP_KERNEL  3, 0x0D, 3 /* Create_Dirty_Excl_D */
    TM_DCACHE_OP_KERNEL  4, 0x11, 1 /* Hit_Inval_D */
    TM_DCACHE_OP_KERNEL  5, 0x15, 0 /* Hit_WB_Inval_D */
    TM_DCACHE_OP_KERNEL  6, 0x19, 0 /* Hit_WB_D */
    TM_ICACHE_OP_KERNEL  7, 0x00, 0 /* Index_Inval_I */
    TM_ICACHE_OP_KERNEL  8, 0x04, 0 /* Index_Load_Tag_I */
    TM_ICACHE_OP_KERNEL  9, 0x08, 1 /* Index_Store_Tag_I */
    TM_ICACHE_OP_KERNEL 10, 0x10, 0 /* Hit_Inval_I */
    TM_ICACHE_OP_KERNEL 11, 0x18, 0 /* Hit_WB_I */

/* =========================================================================
 * Case 1014 (T14): Load Hit / Forced Miss / Uncached LW & Write-Buffer SW (PR #27)
 *   param 0: warm D-cache hit LW at 0x8022_0000
 *   param 1: forced D-cache miss LW at 0x8022_0000 (after CACHE 0x11)
 *   param 2: KSEG1 uncached LW at 0xA022_0000
 *   param 3: 4-element uncached SW burst at 0xA022_0040..0xA022_004C
 *   param 4: 8-element uncached SW burst at 0xA022_0040..0xA022_005C
 * ========================================================================= */
.Lcase_1014:
    jal   .Lmeasure_overhead
    nop
    move  $s4, $v0

    lui   $t4, BUF_K0_HI            /* 0x8022_0000 */
    lui   $t5, BUF_K1_HI            /* 0xA022_0000 */
    lui   $t6, 0x1357
    ori   $t6, $t6, 0x2468          /* sentinel = 0x13572468 */
    cache 0x11, 0($t4)
    sw    $t6, 0($t5)               /* seed RDRAM[0x0022_0000] */

    beq   $s2, $zero, .L1014_p0
    nop
    ori   $t0, $zero, 1
    beq   $s2, $t0, .L1014_p1
    nop
    ori   $t0, $zero, 2
    beq   $s2, $t0, .L1014_p2
    nop
    ori   $t0, $zero, 3
    beq   $s2, $t0, .L1014_p3
    nop
    j     .L1014_p4
    nop

/* 1014/0: warm D-cache hit LW */
    .balign 32
.L1014_p0:
    ori   $s3, $zero, 2
.L1014_p0_pass:
    lw    $t7, 0($t4)               /* ensure warm D-cache line */
    nop
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, .L1014_p0_hot
    nop
    nop
    .balign 32
.L1014_p0_hot:
    mfc0  $t2, $9
    lw    $t7, 0($t4)
    addu  $t8, $t7, $zero
    mfc0  $t3, $9

    addiu $s3, $s3, -1
    bne   $s3, $zero, .L1014_p0_pass
    nop

    subu  $t0, $t3, $t2
    sw    $t0, 0x00($s0)
    sw    $s4, 0x04($s0)
    sw    $t8, 0x08($s0)            /* witness = 0x13572468 */
    j     .Ltm_return
    nop

/* 1014/1: forced D-cache miss LW (after CACHE 0x11) */
    .balign 32
.L1014_p1:
    ori   $s3, $zero, 2
.L1014_p1_pass:
    cache 0x11, 0($t4)              /* Hit_Inval_D -> force miss */
    nop
    nop
    nop
    nop
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, .L1014_p1_hot
    nop
    nop
    .balign 32
.L1014_p1_hot:
    mfc0  $t2, $9
    lw    $t7, 0($t4)
    addu  $t8, $t7, $zero
    mfc0  $t3, $9

    addiu $s3, $s3, -1
    bne   $s3, $zero, .L1014_p1_pass
    nop

    subu  $t0, $t3, $t2
    sw    $t0, 0x00($s0)
    sw    $s4, 0x04($s0)
    sw    $t8, 0x08($s0)            /* witness = 0x13572468 */
    j     .Ltm_return
    nop

/* 1014/2: KSEG1 uncached LW at 0xA022_0000 */
    .balign 32
.L1014_p2:
    ori   $s3, $zero, 2
.L1014_p2_pass:
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, .L1014_p2_hot
    nop
    nop
    .balign 32
.L1014_p2_hot:
    mfc0  $t2, $9
    lw    $t7, 0($t5)
    addu  $t8, $t7, $zero
    mfc0  $t3, $9

    addiu $s3, $s3, -1
    bne   $s3, $zero, .L1014_p2_pass
    nop

    subu  $t0, $t3, $t2
    sw    $t0, 0x00($s0)
    sw    $s4, 0x04($s0)
    sw    $t8, 0x08($s0)            /* witness = 0x13572468 */
    j     .Ltm_return
    nop

/* 1014/3: 4-element uncached SW burst at 0xA022_0040..0xA022_004C */
    .balign 32
.L1014_p3:
    ori   $s3, $zero, 2
.L1014_p3_pass:
    lw    $zero, 0x0040($t5)        /* drain write buffer */
    nop
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, .L1014_p3_hot
    nop
    nop
    .balign 32
.L1014_p3_hot:
    mfc0  $t2, $9
    sw    $t6, 0x0040($t5)
    sw    $t6, 0x0044($t5)
    sw    $t6, 0x0048($t5)
    sw    $t6, 0x004C($t5)
    mfc0  $t3, $9

    addiu $s3, $s3, -1
    bne   $s3, $zero, .L1014_p3_pass
    nop

    lw    $zero, 0x0040($t5)        /* drain after */
    subu  $t0, $t3, $t2
    sw    $t0, 0x00($s0)
    sw    $s4, 0x04($s0)
    ori   $t1, $zero, 4
    sw    $t1, 0x08($s0)            /* n_stores = 4 */
    j     .Ltm_return
    nop

/* 1014/4: 8-element uncached SW burst at 0xA022_0040..0xA022_005C */
    .balign 32
.L1014_p4:
    ori   $s3, $zero, 2
.L1014_p4_pass:
    lw    $zero, 0x0040($t5)        /* drain write buffer */
    nop
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, .L1014_p4_hot
    nop
    nop
    .balign 32
.L1014_p4_hot:
    mfc0  $t2, $9
    sw    $t6, 0x0040($t5)
    sw    $t6, 0x0044($t5)
    sw    $t6, 0x0048($t5)
    sw    $t6, 0x004C($t5)
    sw    $t6, 0x0050($t5)
    sw    $t6, 0x0054($t5)
    sw    $t6, 0x0058($t5)
    sw    $t6, 0x005C($t5)
    mfc0  $t3, $9

    addiu $s3, $s3, -1
    bne   $s3, $zero, .L1014_p4_pass
    nop

    lw    $zero, 0x0040($t5)        /* drain after */
    subu  $t0, $t3, $t2
    sw    $t0, 0x00($s0)
    sw    $s4, 0x04($s0)
    ori   $t1, $zero, 8
    sw    $t1, 0x08($s0)            /* n_stores = 8 */
    j     .Ltm_return
    nop

/* =========================================================================
 * Case 1015 (T15): Likely vs Normal Branch Timing (16x unrolled)
 *   param 0: untaken BEQL (skips delay slot -> t7=0,  t8=16 -> 0x00000010)
 *   param 1: taken   BEQL (execs delay slot -> t7=16, t8=0  -> 0x00100000)
 *   param 2: untaken BEQ  (execs delay slot -> t7=16, t8=16 -> 0x00100010)
 *   param 3: taken   BEQ  (execs delay slot -> t7=16, t8=0  -> 0x00100000)
 * ========================================================================= */
.macro TM_BRANCH_KERNEL idx, br_op, cmp_reg
    .balign 32
.L1015_k_\idx:
    jal   .Lmeasure_overhead
    nop
    move  $s4, $v0

    ori   $t4, $zero, 1
    ori   $t5, $zero, 2
    ori   $s3, $zero, 2
.L1015_pass_\idx:
    ori   $t7, $zero, 0             /* delay-slot counter */
    ori   $t8, $zero, 0             /* fallthrough counter */
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, .L1015_hot_\idx
    nop
    nop
    .balign 32
.L1015_hot_\idx:
    mfc0  $t2, $9
    .rept 16
    \br_op $t4, \cmp_reg, 1f
    addiu $t7, $t7, 1
    addiu $t8, $t8, 1
1:
    .endr
    mfc0  $t3, $9

    addiu $s3, $s3, -1
    bne   $s3, $zero, .L1015_pass_\idx
    nop

    subu  $t0, $t3, $t2
    sll   $t7, $t7, 16
    or    $t7, $t7, $t8             /* (delay_cnt << 16) | fallthrough_cnt */
    sw    $t0, 0x00($s0)
    sw    $s4, 0x04($s0)
    sw    $t7, 0x08($s0)
    j     .Ltm_return
    nop
.endm

.Lcase_1015:
    beq   $s2, $zero, .L1015_k_0
    nop
    ori   $t0, $zero, 1
    beq   $s2, $t0, .L1015_k_1
    nop
    ori   $t0, $zero, 2
    beq   $s2, $t0, .L1015_k_2
    nop
    j     .L1015_k_3
    nop

    TM_BRANCH_KERNEL 0, beql, $t5   /* untaken BEQL */
    TM_BRANCH_KERNEL 1, beql, $t4   /* taken   BEQL */
    TM_BRANCH_KERNEL 2, beq,  $t5   /* untaken BEQ */
    TM_BRANCH_KERNEL 3, beq,  $t4   /* taken   BEQ */

/* =========================================================================
 * Case 1016 (T16): Register Interlocks (CPU & FPU), back-to-back vs +4 NOP
 *   param  0/ 1: (a) 4x (LW -> ADDU)           b2b / +4nop (res 0x00000014)
 *   param  2/ 3: (b) 4x (ADD.S -> ADD.S)       b2b / +4nop (res 0x40400000 = 3.0f)
 *   param  4/ 5: (c) 2x (MUL.D -> ADD.D)       b2b / +4nop (res 0x40280000 = 12.0 hi32)
 *   param  6/ 7: (d) DIV.S -> ADD.S            b2b / +4nop (res 0x40600000 = 3.5f)
 *   param  8/ 9: (e) DIV.D -> ADD.D            b2b / +4nop (res 0x400C0000 = 3.5 hi32)
 *   param 10/11: (f1) MULT -> MFLO             b2b / +4nop (res 0x75CCA2ED)
 *   param 12/13: (f2) DIV -> MFLO              b2b / +4nop (res 0x0006801E)
 * ========================================================================= */
.macro TM_GAP nops
    .if \nops
    sll   $zero, $zero, 0
    sll   $zero, $zero, 0
    sll   $zero, $zero, 0
    sll   $zero, $zero, 0
    .endif
.endm

/* (a) 4x (LW -> ADDU) */
.macro TM_IL_LW_ADDU idx, gap
    .balign 32
.L1016_k_\idx:
    jal   .Lmeasure_overhead
    nop
    move  $s4, $v0

    lui   $t4, BUF_K0_HI
    ori   $t5, $zero, 5
    sw    $t5, 0($t4)               /* warm D-cache line with 5 */
    ori   $s3, $zero, 2
.L1016_pass_\idx:
    lw    $t5, 0($t4)               /* guarantee D-cache hit */
    ori   $t6, $zero, 0
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, .L1016_hot_\idx
    nop
    nop
    .balign 32
.L1016_hot_\idx:
    mfc0  $t2, $9
    .rept 4
    lw    $t5, 0($t4)
    TM_GAP \gap
    addu  $t6, $t6, $t5
    .endr
    mfc0  $t3, $9

    addiu $s3, $s3, -1
    bne   $s3, $zero, .L1016_pass_\idx
    nop

    subu  $t0, $t3, $t2
    sw    $t0, 0x00($s0)
    sw    $s4, 0x04($s0)
    sw    $t6, 0x08($s0)            /* exp 0x00000014 (20) */
    j     .Ltm_return
    nop
.endm

/* (b) 4x dependent ADD.S chain */
.macro TM_IL_ADDS idx, gap
    .balign 32
.L1016_k_\idx:
    jal   .Lmeasure_overhead
    nop
    move  $s4, $v0

    ori   $s3, $zero, 2
.L1016_pass_\idx:
    lui   $t4, 0x3F80               /* 1.0f */
    lui   $t5, 0x3F00               /* 0.5f */
    mtc1  $t4, $f0
    mtc1  $t5, $f2
    nop
    nop
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, .L1016_hot_\idx
    nop
    nop
    .balign 32
.L1016_hot_\idx:
    mfc0  $t2, $9
    add.s $f4, $f0, $f2             /* 1.5f */
    TM_GAP \gap
    add.s $f0, $f4, $f2             /* 2.0f */
    TM_GAP \gap
    add.s $f4, $f0, $f2             /* 2.5f */
    TM_GAP \gap
    add.s $f0, $f4, $f2             /* 3.0f */
    mfc0  $t3, $9

    addiu $s3, $s3, -1
    bne   $s3, $zero, .L1016_pass_\idx
    nop

    mfc1  $t6, $f0
    subu  $t0, $t3, $t2
    sw    $t0, 0x00($s0)
    sw    $s4, 0x04($s0)
    sw    $t6, 0x08($s0)            /* exp 0x40400000 (3.0f) */
    j     .Ltm_return
    nop
.endm

/* (c) 2x dependent (MUL.D -> ADD.D) chain */
.macro TM_IL_MULD_ADDD idx, gap
    .balign 32
.L1016_k_\idx:
    jal   .Lmeasure_overhead
    nop
    move  $s4, $v0

    lui   $t4, BUF_K0_HI
    ori   $t4, $t4, 0x0080          /* 8B-aligned FP scratch */
    lui   $t5, 0x3FF8               /* 1.5 double hi32 */
    sw    $t5, 0x00($t4)
    sw    $zero, 0x04($t4)
    lui   $t5, 0x4000               /* 2.0 double hi32 */
    sw    $t5, 0x08($t4)
    sw    $zero, 0x0C($t4)

    ori   $s3, $zero, 2
.L1016_pass_\idx:
    ldc1  $f0, 0x00($t4)            /* $f0 = 1.5 */
    ldc1  $f2, 0x08($t4)            /* $f2 = 2.0 */
    nop
    nop
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, .L1016_hot_\idx
    nop
    nop
    .balign 32
.L1016_hot_\idx:
    mfc0  $t2, $9
    mul.d $f4, $f0, $f2             /* 3.0 */
    TM_GAP \gap
    add.d $f0, $f4, $f2             /* 5.0 */
    TM_GAP \gap
    mul.d $f4, $f0, $f2             /* 10.0 */
    TM_GAP \gap
    add.d $f0, $f4, $f2             /* 12.0 */
    mfc0  $t3, $9

    addiu $s3, $s3, -1
    bne   $s3, $zero, .L1016_pass_\idx
    nop

    sdc1  $f0, 0x10($t4)
    lw    $t6, 0x10($t4)            /* hi32 of 12.0 = 0x40280000 */
    subu  $t0, $t3, $t2
    sw    $t0, 0x00($s0)
    sw    $s4, 0x04($s0)
    sw    $t6, 0x08($s0)
    j     .Ltm_return
    nop
.endm

/* (d) DIV.S -> ADD.S */
.macro TM_IL_DIVS idx, gap
    .balign 32
.L1016_k_\idx:
    jal   .Lmeasure_overhead
    nop
    move  $s4, $v0

    ori   $s3, $zero, 2
.L1016_pass_\idx:
    lui   $t4, 0x4040               /* 3.0f */
    lui   $t5, 0x4000               /* 2.0f */
    mtc1  $t4, $f0
    mtc1  $t5, $f2
    nop
    nop
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, .L1016_hot_\idx
    nop
    nop
    .balign 32
.L1016_hot_\idx:
    mfc0  $t2, $9
    div.s $f4, $f0, $f2             /* 1.5f */
    TM_GAP \gap
    add.s $f6, $f4, $f2             /* 3.5f */
    mfc0  $t3, $9

    addiu $s3, $s3, -1
    bne   $s3, $zero, .L1016_pass_\idx
    nop

    mfc1  $t6, $f6
    subu  $t0, $t3, $t2
    sw    $t0, 0x00($s0)
    sw    $s4, 0x04($s0)
    sw    $t6, 0x08($s0)            /* exp 0x40600000 (3.5f) */
    j     .Ltm_return
    nop
.endm

/* (e) DIV.D -> ADD.D */
.macro TM_IL_DIVD idx, gap
    .balign 32
.L1016_k_\idx:
    jal   .Lmeasure_overhead
    nop
    move  $s4, $v0

    lui   $t4, BUF_K0_HI
    ori   $t4, $t4, 0x0080
    lui   $t5, 0x4008               /* 3.0 double hi32 */
    sw    $t5, 0x00($t4)
    sw    $zero, 0x04($t4)
    lui   $t5, 0x4000               /* 2.0 double hi32 */
    sw    $t5, 0x08($t4)
    sw    $zero, 0x0C($t4)

    ori   $s3, $zero, 2
.L1016_pass_\idx:
    ldc1  $f0, 0x00($t4)            /* $f0 = 3.0 */
    ldc1  $f2, 0x08($t4)            /* $f2 = 2.0 */
    nop
    nop
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, .L1016_hot_\idx
    nop
    nop
    .balign 32
.L1016_hot_\idx:
    mfc0  $t2, $9
    div.d $f4, $f0, $f2             /* 1.5 */
    TM_GAP \gap
    add.d $f6, $f4, $f2             /* 3.5 */
    mfc0  $t3, $9

    addiu $s3, $s3, -1
    bne   $s3, $zero, .L1016_pass_\idx
    nop

    sdc1  $f6, 0x10($t4)
    lw    $t6, 0x10($t4)            /* hi32 of 3.5 = 0x400C0000 */
    subu  $t0, $t3, $t2
    sw    $t0, 0x00($s0)
    sw    $s4, 0x04($s0)
    sw    $t6, 0x08($s0)
    j     .Ltm_return
    nop
.endm

/* (f1) MULT -> MFLO */
.macro TM_IL_MULT idx, gap
    .balign 32
.L1016_k_\idx:
    jal   .Lmeasure_overhead
    nop
    move  $s4, $v0

    ori   $s3, $zero, 2
.L1016_pass_\idx:
    lui   $t4, 0x0001
    ori   $t4, $t4, 0x2345
    ori   $t5, $zero, 0x6789
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, .L1016_hot_\idx
    nop
    nop
    .balign 32
.L1016_hot_\idx:
    mfc0  $t2, $9
    mult  $t4, $t5
    TM_GAP \gap
    mflo  $t6
    mfc0  $t3, $9

    addiu $s3, $s3, -1
    bne   $s3, $zero, .L1016_pass_\idx
    nop

    subu  $t0, $t3, $t2
    sw    $t0, 0x00($s0)
    sw    $s4, 0x04($s0)
    sw    $t6, 0x08($s0)            /* exp 0x75CCA2ED */
    j     .Ltm_return
    nop
.endm

/* (f2) DIV -> MFLO */
.macro TM_IL_DIV idx, gap
    .balign 32
.L1016_k_\idx:
    jal   .Lmeasure_overhead
    nop
    move  $s4, $v0

    ori   $s3, $zero, 2
.L1016_pass_\idx:
    lui   $t4, 0x7654
    ori   $t4, $t4, 0x3210
    ori   $t5, $zero, 0x1234
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, .L1016_hot_\idx
    nop
    nop
    .balign 32
.L1016_hot_\idx:
    mfc0  $t2, $9
    div   $zero, $t4, $t5
    TM_GAP \gap
    mflo  $t6
    mfc0  $t3, $9

    addiu $s3, $s3, -1
    bne   $s3, $zero, .L1016_pass_\idx
    nop

    subu  $t0, $t3, $t2
    sw    $t0, 0x00($s0)
    sw    $s4, 0x04($s0)
    sw    $t6, 0x08($s0)            /* exp 0x0006801E */
    j     .Ltm_return
    nop
.endm

.Lcase_1016:
    beq   $s2, $zero, .L1016_k_0
    nop
    ori   $t0, $zero, 1
    beq   $s2, $t0, .L1016_k_1
    nop
    ori   $t0, $zero, 2
    beq   $s2, $t0, .L1016_k_2
    nop
    ori   $t0, $zero, 3
    beq   $s2, $t0, .L1016_k_3
    nop
    ori   $t0, $zero, 4
    beq   $s2, $t0, .L1016_k_4
    nop
    ori   $t0, $zero, 5
    beq   $s2, $t0, .L1016_k_5
    nop
    ori   $t0, $zero, 6
    beq   $s2, $t0, .L1016_k_6
    nop
    ori   $t0, $zero, 7
    beq   $s2, $t0, .L1016_k_7
    nop
    ori   $t0, $zero, 8
    beq   $s2, $t0, .L1016_k_8
    nop
    ori   $t0, $zero, 9
    beq   $s2, $t0, .L1016_k_9
    nop
    ori   $t0, $zero, 10
    beq   $s2, $t0, .L1016_k_10
    nop
    ori   $t0, $zero, 11
    beq   $s2, $t0, .L1016_k_11
    nop
    ori   $t0, $zero, 12
    beq   $s2, $t0, .L1016_k_12
    nop
    j     .L1016_k_13
    nop

    TM_IL_LW_ADDU   0, 0
    TM_IL_LW_ADDU   1, 1
    TM_IL_ADDS      2, 0
    TM_IL_ADDS      3, 1
    TM_IL_MULD_ADDD 4, 0
    TM_IL_MULD_ADDD 5, 1
    TM_IL_DIVS      6, 0
    TM_IL_DIVS      7, 1
    TM_IL_DIVD      8, 0
    TM_IL_DIVD      9, 1
    TM_IL_MULT     10, 0
    TM_IL_MULT     11, 1
    TM_IL_DIV      12, 0
    TM_IL_DIV      13, 1

/* =========================================================================
 * Case 1017 (T17): RDP DPC_CLOCK (0xA410_0010) & RSP 64-iter SLL Loop Timing
 *   param 0: DPC_CLOCK delta vs Count delta across 256-NOP CPU loop (32x8)
 *            val0 = dpc_delta (24-bit), val1 = count_delta
 *   param 1: DPC_CLOCK read-only write-ignored check
 *            val0 = write_ignored (1/0), val1 = dpc_delta_across_write (24-bit)
 *   param 2: 64-iteration RSP SLL loop timed by CPU Count until SP_STATUS.HALT
 *            val0 = count_delta, val1 = timed_out, val2 = sp_status, val3 = dmem_witness
 * ========================================================================= */
/* Align both clocks before the measurement, with no retry loop. Under
 * the UNPINNED 2:3 RCP:CPU model, an odd DPC tick needs one extra CPU
 * cycle. Then correct Count half-phase by three cycles to preserve the
 * selected RCP phase. Keep alignment padding outside both branch spans.
 * Only t0/t1 are scratch. Neither sample is subtracted from the result. */
.macro TM_CLOCK_PHASE
    lui   $t0, DPC_REG_HI
    lw    $t0, 0x0010($t0)
    andi  $t0, $t0, 1
    beq   $t0, $zero, 1f
    nop
    nop
1:
    mfc0  $t0, $9
    mfc0  $t1, $9
    beq   $t0, $t1, 2f
    nop
    nop
    nop
    nop
2:
    .balign 32
.endm

.Lcase_1017:
    beq   $s2, $zero, .L1017_p0
    nop
    ori   $t0, $zero, 1
    beq   $s2, $t0, .L1017_p1
    nop
    j     .L1017_p2
    nop

/* 1017/0: DPC_CLOCK vs Count across 256-NOP CPU loop */
    .balign 32
.L1017_p0:
    lui   $t4, DPC_REG_HI           /* 0xA410_0000 */
    ori   $s3, $zero, 2
.L1017_p0_pass:
    TM_CLOCK_PHASE
.L1017_p0_hot:
    mfc0  $t2, $9                   /* c0 */
    lw    $t5, 0x0010($t4)          /* d0 = DPC_CLOCK */
    ori   $t8, $zero, 32            /* 32 iterations * 8 NOPs = 256 NOPs */
.L1017_nop_loop:
    sll   $zero, $zero, 0
    sll   $zero, $zero, 0
    sll   $zero, $zero, 0
    sll   $zero, $zero, 0
    sll   $zero, $zero, 0
    sll   $zero, $zero, 0
    sll   $zero, $zero, 0
    addiu $t8, $t8, -1
    bne   $t8, $zero, .L1017_nop_loop
    sll   $zero, $zero, 0           /* 8th NOP in branch delay slot */
    lw    $t6, 0x0010($t4)          /* d1 = DPC_CLOCK */
    mfc0  $t3, $9                   /* c1 */

    addiu $s3, $s3, -1
    bne   $s3, $zero, .L1017_p0_pass
    nop

    subu  $t0, $t6, $t5
    lui   $t7, 0x00FF
    ori   $t7, $t7, 0xFFFF
    and   $t0, $t0, $t7             /* dpc_delta (24-bit) */
    subu  $t1, $t3, $t2             /* count_delta */

    sw    $t0, 0x00($s0)            /* val0 = dpc_delta */
    sw    $t1, 0x04($s0)            /* val1 = count_delta */
    j     .Ltm_return
    nop

/* 1017/1: DPC_CLOCK read-only write-ignored check */
    .balign 32
.L1017_p1:
    lui   $t4, DPC_REG_HI           /* 0xA410_0000 */
    lui   $t9, 0x0055
    ori   $t9, $t9, 0xAA55          /* XOR pattern */
    lui   $s4, 0x00FF
    ori   $s4, $s4, 0xFFFF          /* 24-bit mask */

    ori   $s3, $zero, 2
.L1017_p1_pass:
    TM_CLOCK_PHASE
.L1017_p1_hot:
    lw    $t5, 0x0010($t4)          /* before */
    xor   $t7, $t5, $t9
    and   $t7, $t7, $s4             /* written = (before ^ 0x0055AA55) & 0x00FFFFFF */
    sw    $t7, 0x0010($t4)          /* write to read-only DPC_CLOCK (must be ignored) */
    lw    $t6, 0x0010($t4)          /* after */

    addiu $s3, $s3, -1
    bne   $s3, $zero, .L1017_p1_pass
    nop

    and   $t5, $t5, $s4             /* before24 */
    and   $t6, $t6, $s4             /* after24 */
    subu  $t0, $t6, $t5
    and   $t0, $t0, $s4             /* delta24 = (after - before) & 0xFFFFFF */

    /* write_ignored = (after != written && delta24 < 0x1000) ? 1 : 0 */
    ori   $t1, $zero, 0
    beq   $t6, $t7, .L1017_p1_store
    nop
    sltiu $t2, $t0, 0x1000
    beq   $t2, $zero, .L1017_p1_store
    nop
    ori   $t1, $zero, 1
.L1017_p1_store:
    sw    $t1, 0x00($s0)            /* val0 = write_ignored */
    sw    $t0, 0x04($s0)            /* val1 = dpc_delta_across_write */
    j     .Ltm_return
    nop

/* 1017/2: 64-iteration RSP SLL loop timed by CPU Count until SP_STATUS.HALT */
    .balign 32
.L1017_p2:
    lui   $t4, SP_REG_HI            /* 0xA404_0000 */
    lui   $t5, SP_DMEM_HI           /* 0xA400_0000 */
    lui   $s5, SP_PC_HI             /* 0xA408_0000 */

    /* Halt RSP and wait for SP DMA idle (bounded) */
    ori   $t0, $zero, SP_STATUS_HALT
    sw    $t0, 0x0010($t4)
    lui   $t1, 0x0003
    ori   $t1, $t1, 0x0D40          /* 200000 */
.L1017_dma_wait:
    lw    $t2, 0x0018($t4)          /* SP_DMA_BUSY */
    beq   $t2, $zero, .L1017_load_imem
    addiu $t1, $t1, -1
    bne   $t1, $zero, .L1017_dma_wait
    nop
    /* DMA never went idle. Report a timeout without touching IMEM. */
    ori   $t0, $zero, 1
    sw    $t0, 0x04($s0)
    j     .Ltm_return
    nop

.L1017_load_imem:
    /* Copy 8-word RSP SLL loop microcode into SP_IMEM (0xA400_1000) */
    la    $t6, .Lrsp_ucode_sll64
    ori   $t7, $t5, 0x1000          /* 0xA400_1000 = SP_IMEM */
    ori   $t8, $zero, 8
.L1017_imem_loop:
    lw    $t9, 0($t6)
    sw    $t9, 0($t7)
    addiu $t6, $t6, 4
    addiu $t7, $t7, 4
    addiu $t8, $t8, -1
    bne   $t8, $zero, .L1017_imem_loop
    nop
    /* Trailing safety NOP + BREAK */
    sw    $zero, 0($t7)
    ori   $t9, $zero, 0x000D
    sw    $t9, 4($t7)

    ori   $s3, $zero, 2             /* pass 0 warmup, pass 1 measured */
.L1017_p2_pass:
    ori   $t0, $zero, SP_STATUS_HALT
    sw    $t0, 0x0010($t4)          /* ensure halted */
    sw    $zero, 0x0100($t5)        /* clear DMEM[0x100] witness */
    sw    $zero, 0x0000($s5)        /* SP_PC = 0 */

    TM_CLOCK_PHASE
.L1017_p2_hot:
    ori   $t9, $zero, SP_STATUS_RUN
    lui   $t7, 0x0003
    ori   $t7, $t7, 0x0D40          /* 200000 max polls */
    mfc0  $t2, $9                   /* start_count */
    sw    $t9, 0x0010($t4)          /* unhalt RSP */
.L1017_rsp_poll:
    lw    $t6, 0x0010($t4)          /* SP_STATUS */
    andi  $t8, $t6, 1               /* HALT bit */
    bne   $t8, $zero, .L1017_rsp_halted
    addiu $t7, $t7, -1
    bne   $t7, $zero, .L1017_rsp_poll
    nop
.L1017_rsp_halted:
    mfc0  $t3, $9                   /* end_count */

    /* A warmup timeout must survive even if a retry would succeed. */
    beq   $t8, $zero, .L1017_force_halt
    addiu $s3, $s3, -1
    bne   $s3, $zero, .L1017_p2_pass
    nop

    /* Check timeout; force halt if needed */
    ori   $t9, $zero, 0             /* timed_out = 0 */
    b     .L1017_p2_read
    nop
.L1017_force_halt:
    ori   $t9, $zero, 1
    ori   $t0, $zero, SP_STATUS_HALT
    sw    $t0, 0x0010($t4)
    lw    $t6, 0x0010($t4)

.L1017_p2_read:
    lw    $t7, 0x0100($t5)          /* dmem_witness (exp 0x00024680) */
    subu  $t0, $t3, $t2             /* count_delta */
    andi  $t6, $t6, 0xFFFF

    sw    $t0, 0x00($s0)            /* val0 = count_delta */
    sw    $t9, 0x04($s0)            /* val1 = timed_out */
    sw    $t6, 0x08($s0)            /* val2 = sp_status & 0xFFFF */
    sw    $t7, 0x0C($s0)            /* val3 = dmem_witness */
    j     .Ltm_return
    nop

/* =========================================================================
 * Minimal 64-iteration RSP scalar SLL loop microcode (8 words):
 *   0x000: ori   $1, $0, 64        (0x34010040)
 *   0x004: ori   $3, $0, 0x1234    (0x34031234)
 *   0x008: sll   $2, $3, 5         (0x00031140) -> $2 = 0x00024680
 *   0x00C: addiu $1, $1, -1        (0x2421FFFF)
 *   0x010: bne   $1, $0, -3        (0x1420FFFD) -> target 0x008
 *   0x014: sll   $0, $0, 0         (0x00000000) (branch delay slot)
 *   0x018: sw    $2, 0x100($0)     (0xAC020100) (store witness to DMEM[0x100])
 *   0x01C: break                   (0x0000000D)
 * ========================================================================= */
    .balign 16
.Lrsp_ucode_sll64:
    .word 0x34010040
    .word 0x34031234
    .word 0x00031140
    .word 0x2421FFFF
    .word 0x1420FFFD
    .word 0x00000000
    .word 0xAC020100
    .word 0x0000000D
