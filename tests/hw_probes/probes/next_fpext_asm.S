/* Handwritten MIPS III COP1 FPU extended functional probe (`next_fpext`).
 * NEC VR4300 User's Manual (U10504EJ7V0UMJ1) Ch. 7, 8, 17.
 * https://n64brew.dev/wiki/COP1
 *
 * Raw IEEE-754-1985 bit patterns only. VR4300i QNaN has fraction MSB=0
 * (0x7FBFFFFF / 0x7FF7FFFF_FFFFFFFF), SNaN has fraction MSB=1.
 * Every measured FPU instruction runs inside an ExcDiag trap-recovery wrapper
 * so unexpected traps or missing traps both record cleanly without hanging.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_fpext
    .globl probe_fpext_end

    .macro save32 reg
    sw      \reg, 0($a0)
    addiu   $a0, $a0, 4
    .endm

    .macro loadf32 freg, val
    lui     $t8, ((\val >> 16) & 0xffff)
    ori     $t8, $t8, (\val & 0xffff)
    mtc1    $t8, \freg
    .endm

    .macro loadf64 freg, hi, lo
    lui     $t8, ((\hi >> 16) & 0xffff)
    ori     $t8, $t8, (\hi & 0xffff)
    dsll32  $t8, $t8, 0
    lui     $t9, ((\lo >> 16) & 0xffff)
    ori     $t9, $t9, (\lo & 0xffff)
    dsll32  $t9, $t9, 0
    dsrl32  $t9, $t9, 0
    or      $t8, $t8, $t9
    dmtc1   $t8, \freg
    .endm

    /* Arm ExcDiag ($s7 = 0xA03F_E800), seed $f6 = 0xDEADBEEF_DEADBEEF, set FCSR */
    .macro fpu_arm rec_lbl, fcsr_val
    sw      $zero, 0x00($s7)
    ori     $t8, $zero, 4
    sw      $t8, 0x04($s7)
    la      $t8, \rec_lbl
    sw      $t8, 0x08($s7)
    sw      $zero, 0x0C($s7)
    sw      $zero, 0x10($s7)
    sw      $zero, 0x34($s7)
    dmtc1   $s6, $f6
    lui     $t8, ((\fcsr_val >> 16) & 0xffff)
    ori     $t8, $t8, (\fcsr_val & 0xffff)
    ctc1    $t8, $31
    nop
    nop
    .endm

    /* Pack (exc_count[31:28] | ExcCode[22:18] | FCSR[24:23,17:0]) -> $t1 */
    .macro fpu_pack_status
    sw      $zero, 0x08($s7)
    cfc1    $t2, $31
    nop
    lw      $t3, 0x00($s7)          /* exc_count */
    lw      $t4, 0x0C($s7)          /* first_cause */
    andi    $t3, $t3, 0xF
    sll     $t3, $t3, 28
    srl     $t4, $t4, 2
    andi    $t4, $t4, 0x1F
    sll     $t4, $t4, 18
    lui     $t5, 0x0183
    ori     $t5, $t5, 0xFFFF
    and     $t2, $t2, $t5
    or      $t1, $t3, $t4
    or      $t1, $t1, $t2
    .endm

    .macro fpu_save_lo_status
    fpu_pack_status
    mfc1    $t0, $f6
    nop
    save32  $t0
    save32  $t1
    .endm

    .macro fpu_save_hi_status
    fpu_pack_status
    dmfc1   $t0, $f6
    nop
    dsrl32  $t0, $t0, 0
    save32  $t0
    save32  $t1
    .endm

    /* Sweep all 16 condition codes (0..15) for C.cond.fmt $f2, $f4
     * Outputs 2 words: (16-bit C mask, 16-bit Cause.V mask). */
    .macro cmp_sweep fmt_hi
    or      $s0, $zero, $zero       /* C mask */
    or      $s1, $zero, $zero       /* Cause.V mask */
    .irp cond, 0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15
    lui     $t8, 0x0100             /* FS=1, C=0, Cause=0, Enable=0, Flags=0 */
    ctc1    $t8, $31
    nop
    nop
    .word   (\fmt_hi | 0x00041030 | \cond)
    nop
    cfc1    $t0, $31
    nop
    srl     $t1, $t0, 23
    andi    $t1, $t1, 1
    sll     $t1, $t1, \cond
    or      $s0, $s0, $t1
    srl     $t2, $t0, 16
    andi    $t2, $t2, 1
    sll     $t2, $t2, \cond
    or      $s1, $s1, $t2
    .endr
    save32  $s0
    save32  $s1
    .endm

    .macro trap_rec epc_lbl
    sw      $zero, 0x08($s7)
    cfc1    $t5, $31
    nop
    lw      $t0, 0x00($s7)          /* exc_count */
    lw      $t1, 0x0C($s7)          /* first_cause */
    lw      $t2, 0x10($s7)          /* first_epc */
    la      $t3, \epc_lbl
    xor     $t2, $t2, $t3
    sltiu   $t2, $t2, 1             /* epc_ok */
    sll     $t2, $t2, 16
    andi    $t0, $t0, 0xF
    sll     $t0, $t0, 20
    lui     $t4, 0x8000
    ori     $t4, $t4, 0x007C
    and     $t1, $t1, $t4
    or      $t1, $t1, $t0
    or      $t1, $t1, $t2
    save32  $t1
    lui     $t4, 0x0183
    ori     $t4, $t4, 0xFFFF
    and     $t5, $t5, $t4
    save32  $t5
    .endm

probe_fpext:
    addiu   $sp, $sp, -40
    sw      $s0, 0($sp)
    sw      $s1, 4($sp)
    sw      $s2, 8($sp)
    sw      $s3, 12($sp)
    sw      $s4, 16($sp)
    sw      $s5, 20($sp)
    sw      $s6, 24($sp)
    sw      $s7, 28($sp)
    sw      $ra, 32($sp)

    lui     $s7, 0xA03F
    ori     $s7, $s7, 0xE800

    /* $s6 = 0xDEADBEEF_DEADBEEF sentinel */
    lui     $s6, 0xDEAD
    ori     $s6, $s6, 0xBEEF
    dsll32  $t8, $s6, 0
    dsrl32  $t8, $t8, 0
    dsll32  $s6, $s6, 0
    or      $s6, $s6, $t8

    /* 3199: Preflight magic "FPEX" */
    lui     $t0, 0x4650
    ori     $t0, $t0, 0x4558
    save32  $t0

    /* =====================================================================
     * 3100: Subnormal outputs (underflow) with FS=1 vs FS=0 (12 words)
     * ===================================================================== */
    /* 1. FS=1, RM=RN: MUL.S (2^-80 * 2^-80) -> +0.0 */
    loadf32 $f2, 0x17800000
    fpu_arm .L3100_1, 0x01000000
    mul.s   $f6, $f2, $f2
    nop
.L3100_1:
    fpu_save_lo_status

    /* 2. FS=1, RM=RP (2): MUL.S (2^-80 * 2^-80) -> +2^-126 (min normal!) */
    fpu_arm .L3100_2, 0x01000002
    mul.s   $f6, $f2, $f2
    nop
.L3100_2:
    fpu_save_lo_status

    /* 3. FS=1, RM=RN: DIV.S (2^-100 / 2^40) -> +0.0 */
    loadf32 $f2, 0x0D800000
    loadf32 $f4, 0x53800000
    fpu_arm .L3100_3, 0x01000000
    div.s   $f6, $f2, $f4
    nop
.L3100_3:
    fpu_save_lo_status

    /* 4. FS=1, RM=RN: MUL.D (2^-600 * 2^-600) -> +0.0 */
    loadf64 $f2, 0x1A700000, 0x00000000
    fpu_arm .L3100_4, 0x01000000
    mul.d   $f6, $f2, $f2
    nop
.L3100_4:
    fpu_save_hi_status

    /* 5. FS=0, RM=RN: MUL.S (2^-80 * 2^-80) -> traps E (ExcCode=15) */
    loadf32 $f2, 0x17800000
    fpu_arm .L3100_5, 0x00000000
    mul.s   $f6, $f2, $f2
    nop
.L3100_5:
    fpu_save_lo_status

    /* 6. FS=0, RM=RN: MUL.D (2^-600 * 2^-600) -> traps E (ExcCode=15) */
    loadf64 $f2, 0x1A700000, 0x00000000
    fpu_arm .L3100_6, 0x00000000
    mul.d   $f6, $f2, $f2
    nop
.L3100_6:
    fpu_save_hi_status

    /* =====================================================================
     * 3101: Subnormal INPUTS under FS=1 (VR4300i traps E even with FS=1!)
     * (12 words)
     * ===================================================================== */
    loadf32 $f2, 0x00000001         /* 2^-149 (subnormal) */
    loadf32 $f4, 0x3F800000         /* +1.0f */
    loadf32 $f8, 0x40000000         /* +2.0f */

    fpu_arm .L3101_1, 0x01000000
    add.s   $f6, $f2, $f4
    nop
.L3101_1:
    fpu_save_lo_status

    fpu_arm .L3101_2, 0x01000000
    sub.s   $f6, $f4, $f2
    nop
.L3101_2:
    fpu_save_lo_status

    fpu_arm .L3101_3, 0x01000000
    mul.s   $f6, $f2, $f8
    nop
.L3101_3:
    fpu_save_lo_status

    fpu_arm .L3101_4, 0x01000000
    div.s   $f6, $f2, $f8
    nop
.L3101_4:
    fpu_save_lo_status

    fpu_arm .L3101_5, 0x01000000
    sqrt.s  $f6, $f2
    nop
.L3101_5:
    fpu_save_lo_status

    loadf64 $f2, 0x00000000, 0x00000001  /* 2^-1074 (subnormal double) */
    loadf64 $f4, 0x3FF00000, 0x00000000  /* +1.0d */
    fpu_arm .L3101_6, 0x01000000
    add.d   $f6, $f2, $f4
    nop
.L3101_6:
    fpu_save_hi_status

    /* =====================================================================
     * 3102: ROUND/TRUNC/CEIL/FLOOR.W.S with FCSR.RM=3 (must ignore RM!)
     * (12 words)
     * ===================================================================== */
    loadf32 $f2, 0x40200000         /* +2.5f */
    fpu_arm .L3102_1, 0x01000003
    round.w.s $f6, $f2
    nop
.L3102_1:
    fpu_save_lo_status

    loadf32 $f2, 0x40600000         /* +3.5f */
    fpu_arm .L3102_2, 0x01000003
    round.w.s $f6, $f2
    nop
.L3102_2:
    fpu_save_lo_status

    loadf32 $f2, 0xC0200000         /* -2.5f */
    fpu_arm .L3102_3, 0x01000003
    round.w.s $f6, $f2
    nop
.L3102_3:
    fpu_save_lo_status

    fpu_arm .L3102_4, 0x01000003
    trunc.w.s $f6, $f2
    nop
.L3102_4:
    fpu_save_lo_status

    loadf32 $f2, 0xBFA00000         /* -1.25f */
    fpu_arm .L3102_5, 0x01000003
    ceil.w.s $f6, $f2
    nop
.L3102_5:
    fpu_save_lo_status

    loadf32 $f2, 0x40200000         /* +2.5f */
    fpu_arm .L3102_6, 0x01000003
    floor.w.s $f6, $f2
    nop
.L3102_6:
    fpu_save_lo_status

    /* =====================================================================
     * 3103: CVT.W.S / CVT.W.D boundary, out-of-range, -Inf, QNaN (12 words)
     * ===================================================================== */
    loadf32 $f2, 0xCF000000         /* -2^31 exact */
    fpu_arm .L3103_1, 0x01000000
    cvt.w.s $f6, $f2
    nop
.L3103_1:
    fpu_save_lo_status

    loadf32 $f2, 0x4F000000         /* +2^31 out-of-range */
    fpu_arm .L3103_2, 0x01000000
    cvt.w.s $f6, $f2
    nop
.L3103_2:
    fpu_save_lo_status

    loadf32 $f2, 0xFF800000         /* -Inf */
    fpu_arm .L3103_3, 0x01000000
    cvt.w.s $f6, $f2
    nop
.L3103_3:
    fpu_save_lo_status

    loadf32 $f2, 0x7FBFFFFF         /* VR4300i QNaN */
    fpu_arm .L3103_4, 0x01000000
    cvt.w.s $f6, $f2
    nop
.L3103_4:
    fpu_save_lo_status

    loadf64 $f2, 0xC1E00000, 0x00200000  /* -2^31 - 1 */
    fpu_arm .L3103_5, 0x01000000
    cvt.w.d $f6, $f2
    nop
.L3103_5:
    fpu_save_lo_status

    loadf64 $f2, 0x41DFFFFF, 0xFFC00000  /* +2^31 - 1 exact */
    fpu_arm .L3103_6, 0x01000000
    cvt.w.d $f6, $f2
    nop
.L3103_6:
    fpu_save_lo_status

    /* =====================================================================
     * 3104: CVT.L.{S,D} and ROUND/TRUNC/CEIL/FLOOR.L.D in-range (12 words)
     * ===================================================================== */
    loadf32 $f2, 0x4F800000         /* +2^32 */
    fpu_arm .L3104_1, 0x01000000
    cvt.l.s $f6, $f2
    nop
.L3104_1:
    sw      $zero, 0x08($s7)
    dmfc1   $t0, $f6
    nop
    dsrl32  $t1, $t0, 0
    save32  $t1                     /* hi = 1 */
    save32  $t0                     /* lo = 0 */

    loadf64 $f2, 0xC1F00000, 0x00100000  /* -(2^32 + 1) */
    fpu_arm .L3104_2, 0x01000000
    cvt.l.d $f6, $f2
    nop
.L3104_2:
    sw      $zero, 0x08($s7)
    dmfc1   $t0, $f6
    nop
    dsrl32  $t1, $t0, 0
    save32  $t1                     /* hi = 0xFFFFFFFE */
    save32  $t0                     /* lo = 0xFFFFFFFF */

    loadf64 $f2, 0x40040000, 0x00000000  /* +2.5 */
    fpu_arm .L3104_3, 0x01000003
    round.l.d $f6, $f2
    nop
.L3104_3:
    fpu_save_lo_status

    loadf64 $f2, 0xC0040000, 0x00000000  /* -2.5 */
    fpu_arm .L3104_4, 0x01000003
    trunc.l.d $f6, $f2
    nop
.L3104_4:
    fpu_save_lo_status

    loadf64 $f2, 0xBFF40000, 0x00000000  /* -1.25 */
    fpu_arm .L3104_5, 0x01000003
    ceil.l.d $f6, $f2
    nop
.L3104_5:
    fpu_save_lo_status

    fpu_arm .L3104_6, 0x01000003
    floor.l.d $f6, $f2
    nop
.L3104_6:
    fpu_save_lo_status

    /* =====================================================================
     * 3105: CVT.L.{S,D} 2^53 boundary, Inf, QNaN -> Unimplemented (E) trap
     * (12 words)
     * ===================================================================== */
    loadf64 $f2, 0x43300000, 0x00000000  /* 2^52 (in range) */
    fpu_arm .L3105_1, 0x01000000
    cvt.l.d $f6, $f2
    nop
.L3105_1:
    fpu_save_hi_status

    loadf64 $f2, 0x433FFFFF, 0xFFFFFFFF  /* 2^53 - 1 (in range) */
    fpu_arm .L3105_2, 0x01000000
    cvt.l.d $f6, $f2
    nop
.L3105_2:
    fpu_save_hi_status

    loadf64 $f2, 0x43400000, 0x00000000  /* 2^53 -> E trap on VR4300i */
    fpu_arm .L3105_3, 0x01000000
    cvt.l.d $f6, $f2
    nop
.L3105_3:
    fpu_save_hi_status

    loadf64 $f2, 0xC3400000, 0x00000000  /* -2^53 -> E trap on VR4300i */
    fpu_arm .L3105_4, 0x01000000
    cvt.l.d $f6, $f2
    nop
.L3105_4:
    fpu_save_hi_status

    loadf32 $f2, 0x7F800000              /* +Inf -> E trap on VR4300i */
    fpu_arm .L3105_5, 0x01000000
    cvt.l.s $f6, $f2
    nop
.L3105_5:
    fpu_save_hi_status

    loadf64 $f2, 0x7FF7FFFF, 0xFFFFFFFF  /* VR4300i double QNaN -> E trap */
    fpu_arm .L3105_6, 0x01000000
    cvt.l.d $f6, $f2
    nop
.L3105_6:
    fpu_save_hi_status

    /* =====================================================================
     * 3106: All 16 C.cond.S and C.cond.D on (-0,+0), (1,2), (QNaN,1)
     * (12 words)
     * ===================================================================== */
    loadf32 $f2, 0x80000000         /* -0.0f */
    loadf32 $f4, 0x00000000         /* +0.0f */
    cmp_sweep 0x46000000

    loadf32 $f2, 0x3F800000         /* 1.0f */
    loadf32 $f4, 0x40000000         /* 2.0f */
    cmp_sweep 0x46000000

    loadf32 $f2, 0x7FBFFFFF         /* VR4300i QNaN */
    loadf32 $f4, 0x3F800000         /* 1.0f */
    cmp_sweep 0x46000000

    loadf64 $f2, 0x80000000, 0x00000000  /* -0.0d */
    loadf64 $f4, 0x00000000, 0x00000000  /* +0.0d */
    cmp_sweep 0x46200000

    loadf64 $f2, 0x3FF00000, 0x00000000  /* 1.0d */
    loadf64 $f4, 0x40000000, 0x00000000  /* 2.0d */
    cmp_sweep 0x46200000

    loadf64 $f2, 0x7FF7FFFF, 0xFFFFFFFF  /* VR4300i QNaN */
    loadf64 $f4, 0x3FF00000, 0x00000000  /* 1.0d */
    cmp_sweep 0x46200000

    /* =====================================================================
     * 3107: SQRT.S / SQRT.D on -0.0, -1.0, +Inf (12 words)
     * ===================================================================== */
    loadf32 $f2, 0x80000000         /* -0.0f -> MUST preserve -0.0f */
    fpu_arm .L3107_1, 0x01000000
    sqrt.s  $f6, $f2
    nop
.L3107_1:
    fpu_save_lo_status

    loadf32 $f2, 0xBF800000         /* -1.0f -> QNaN + Cause.V|Flags.V */
    fpu_arm .L3107_2, 0x01000000
    sqrt.s  $f6, $f2
    nop
.L3107_2:
    fpu_save_lo_status

    loadf32 $f2, 0x7F800000         /* +Inf -> +Inf */
    fpu_arm .L3107_3, 0x01000000
    sqrt.s  $f6, $f2
    nop
.L3107_3:
    fpu_save_lo_status

    loadf64 $f2, 0x80000000, 0x00000000  /* -0.0d */
    fpu_arm .L3107_4, 0x01000000
    sqrt.d  $f6, $f2
    nop
.L3107_4:
    fpu_save_hi_status

    loadf64 $f2, 0xBFF00000, 0x00000000  /* -1.0d */
    fpu_arm .L3107_5, 0x01000000
    sqrt.d  $f6, $f2
    nop
.L3107_5:
    fpu_save_hi_status

    loadf64 $f2, 0x7FF00000, 0x00000000  /* +Inf */
    fpu_arm .L3107_6, 0x01000000
    sqrt.d  $f6, $f2
    nop
.L3107_6:
    fpu_save_hi_status

    /* =====================================================================
     * 3108: ABS.{S,D} and NEG.{S,D} on -0.0, +0.0, and QNaN (12 words)
     * ===================================================================== */
    loadf32 $f2, 0x80000000         /* -0.0f */
    fpu_arm .L3108_1, 0x01000000
    abs.s   $f6, $f2
    nop
.L3108_1:
    fpu_save_lo_status

    loadf32 $f2, 0x00000000         /* +0.0f */
    fpu_arm .L3108_2, 0x01000000
    neg.s   $f6, $f2
    nop
.L3108_2:
    fpu_save_lo_status

    loadf32 $f2, 0x80000000         /* -0.0f */
    fpu_arm .L3108_3, 0x01000000
    neg.s   $f6, $f2
    nop
.L3108_3:
    fpu_save_lo_status

    loadf32 $f2, 0xFFBFFFFF         /* -QNaN (VR4300i) */
    fpu_arm .L3108_4, 0x01000000
    abs.s   $f6, $f2
    nop
.L3108_4:
    fpu_save_lo_status

    loadf32 $f2, 0x7FBFFFFF         /* +QNaN (VR4300i) */
    fpu_arm .L3108_5, 0x01000000
    neg.s   $f6, $f2
    nop
.L3108_5:
    fpu_save_lo_status

    loadf64 $f2, 0xFFF7FFFF, 0xFFFFFFFF  /* -QNaN double (VR4300i) */
    fpu_arm .L3108_6, 0x01000000
    abs.d   $f6, $f2
    nop
.L3108_6:
    fpu_save_hi_status

    /* =====================================================================
     * 3109: Enabled FPU traps (Enable.Z ordinary & BD, Enable.V, Enable.O,
     * CTC1 self-trap) (10 words)
     * ===================================================================== */
    loadf32 $f2, 0x3F800000         /* 1.0f */
    loadf32 $f4, 0x00000000         /* 0.0f */
    fpu_arm .L3109_1_rec, 0x01000400  /* FS=1, Enable.Z=1 */
.L3109_1_epc:
    div.s   $f6, $f2, $f4
    nop
.L3109_1_rec:
    trap_rec .L3109_1_epc

    /* Enable.Z in branch delay slot! */
    fpu_arm .L3109_2_rec, 0x01000400
.L3109_2_epc:
    beq     $zero, $zero, .L3109_2_rec
    div.s   $f6, $f2, $f4
.L3109_2_rec:
    trap_rec .L3109_2_epc

    /* Enable.V: +Inf + -Inf */
    loadf32 $f2, 0x7F800000
    loadf32 $f4, 0xFF800000
    fpu_arm .L3109_3_rec, 0x01000800  /* FS=1, Enable.V=1 */
.L3109_3_epc:
    add.s   $f6, $f2, $f4
    nop
.L3109_3_rec:
    trap_rec .L3109_3_epc

    /* Enable.O: 2^100 * 2^100 */
    loadf32 $f2, 0x71800000
    fpu_arm .L3109_4_rec, 0x01000200  /* FS=1, Enable.O=1 */
.L3109_4_epc:
    mul.s   $f6, $f2, $f2
    nop
.L3109_4_rec:
    trap_rec .L3109_4_epc

    /* CTC1 writing Enable.V=1 AND Cause.V=1 simultaneously -> traps immediately! */
    fpu_arm .L3109_5_rec, 0x01000000
    lui     $t8, 0x0101
    ori     $t8, $t8, 0x0800        /* FS=1, Cause.V=1, Enable.V=1 */
.L3109_5_epc:
    ctc1    $t8, $31
    nop
    nop
.L3109_5_rec:
    trap_rec .L3109_5_epc

    /* Restore clean FCSR = 0x01000000 */
    lui     $t8, 0x0100
    ctc1    $t8, $31
    nop
    nop

    lw      $s0, 0($sp)
    lw      $s1, 4($sp)
    lw      $s2, 8($sp)
    lw      $s3, 12($sp)
    lw      $s4, 16($sp)
    lw      $s5, 20($sp)
    lw      $s6, 24($sp)
    lw      $s7, 28($sp)
    lw      $ra, 32($sp)
    jr      $ra
    addiu   $sp, $sp, 40
probe_fpext_end:
