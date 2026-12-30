/* Handwritten MIPS III functional probe: 64-bit ALU, shifts, mul/div,
 * unaligned load/store pairs, and trapping arithmetic overflow.
 *
 * NEC VR4300 User's Manual (U10504EJ7V0UMJ1) Ch. 16.
 * No timing assumptions. Scratch memory is uncached KSEG1 0xA024_0000..0xA024_01FF.
 * ExcDiag is uncached KSEG1 0xA03F_E800 (common/exc_handler.S).
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_alu64
    .globl probe_alu64_end

    .macro save32 reg
    sw      \reg, 0($a0)
    addiu   $a0, $a0, 4
    .endm

    .macro save64 reg
    dsrl32  $t9, \reg, 0
    sw      $t9, 0($a0)
    sw      \reg, 4($a0)
    addiu   $a0, $a0, 8
    .endm

    .macro load64 dst, hi, lo
    lui     \dst, ((\hi >> 16) & 0xffff)
    ori     \dst, \dst, (\hi & 0xffff)
    dsll32  \dst, \dst, 0
    lui     $t8, ((\lo >> 16) & 0xffff)
    ori     $t8, $t8, (\lo & 0xffff)
    dsll32  $t8, $t8, 0
    dsrl32  $t8, $t8, 0
    or      \dst, \dst, $t8
    .endm

    /* Arm ExcDiag at $s7 (0xA03F_E800), run trapping instruction, check EPC & dest */
    .macro ovf_arm rec_lbl
    sw      $zero, 0x00($s7)        /* exc_count = 0 */
    ori     $t8, $zero, 4
    sw      $t8, 0x04($s7)          /* max_exc = 4 */
    la      $t8, \rec_lbl
    sw      $t8, 0x08($s7)          /* recovery_pc */
    sw      $zero, 0x0C($s7)        /* first_cause = 0 */
    sw      $zero, 0x10($s7)        /* first_epc = 0 */
    sw      $zero, 0x34($s7)        /* overflowed = 0 */
    lui     $s4, 0x5ABE
    ori     $s4, $s4, 0x1234        /* sentinel destination */
    .endm

    .macro ovf_record epc_lbl
    sw      $zero, 0x08($s7)        /* disarm recovery_pc */
    lw      $t0, 0x00($s7)          /* exc_count */
    lw      $t1, 0x0C($s7)          /* first_cause */
    lw      $t2, 0x10($s7)          /* first_epc */
    la      $t3, \epc_lbl
    xor     $t2, $t2, $t3
    sltiu   $t2, $t2, 1             /* epc_ok = (first_epc == epc_lbl) */
    sll     $t2, $t2, 8
    lui     $t4, 0x8000
    ori     $t4, $t4, 0x007C
    and     $t1, $t1, $t4           /* BD | ExcCode */
    andi    $t0, $t0, 0x0003
    or      $t1, $t1, $t0
    or      $t1, $t1, $t2
    save32  $t1
    save32  $s4
    .endm

probe_alu64:
    /* Save callee-saved registers $s0..$s7 on stack */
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

    /* 3099: Preflight magic "AL64" */
    lui     $t0, 0x414C
    ori     $t0, $t0, 0x3634
    save32  $t0

    /* =====================================================================
     * 3000: 64-bit fixed shifts (DSLL/DSRL/DSRA/DSLL32/DSRL32/DSRA32)
     * V = 0x81234567_89ABCDEF (12 words)
     * ===================================================================== */
    load64  $s0, 0x81234567, 0x89ABCDEF
    dsll    $t0, $s0, 4
    save64  $t0
    dsrl    $t0, $s0, 4
    save64  $t0
    dsra    $t0, $s0, 4
    save64  $t0
    dsll32  $t0, $s0, 4
    save64  $t0
    dsrl32  $t0, $s0, 4
    save64  $t0
    dsra32  $t0, $s0, 4
    save64  $t0

    /* =====================================================================
     * 3001: 64-bit variable shifts with & 63 masking (DSLLV/DSRLV/DSRAV)
     * (12 words)
     * ===================================================================== */
    lui     $t1, 0xFFFF
    ori     $t1, $t1, 0xFFC4        /* & 63 = 4 */
    dsllv   $t0, $s0, $t1
    save64  $t0
    ori     $t1, $zero, 0x0064      /* & 63 = 36 */
    dsllv   $t0, $s0, $t1
    save64  $t0
    lui     $t1, 0xFFFF
    ori     $t1, $t1, 0xFFE4        /* & 63 = 36 */
    dsrlv   $t0, $s0, $t1
    save64  $t0
    ori     $t1, $zero, 0x0040      /* & 63 = 0 */
    dsrlv   $t0, $s0, $t1
    save64  $t0
    lui     $t1, 0x1234
    ori     $t1, $t1, 0x5664        /* & 63 = 36 */
    dsrav   $t0, $s0, $t1
    save64  $t0
    ori     $t1, $zero, 0x003F      /* & 63 = 63 */
    dsrav   $t0, $s0, $t1
    save64  $t0

    /* =====================================================================
     * 3002: 32-bit shifts on NON-CANONICAL 64-bit inputs (sign-extension
     * of bit 31 to 64 bits and & 31 shift-amount masking) (12 words)
     * ===================================================================== */
    load64  $s1, 0x12345678, 0x80000004
    load64  $s2, 0xDEADBEEF, 0x40000004
    sll     $t0, $s1, 0             /* non-canonical bit31=1 -> sign-ext FFFFFFFF */
    save64  $t0
    sll     $t0, $s2, 1             /* shifts into bit31 -> sign-ext FFFFFFFF */
    save64  $t0
    srl     $t0, $s1, 1             /* upper 32 bits must NOT shift into bit31 */
    save64  $t0
    srl     $t0, $s1, 0             /* shift by 0 MUST still sign-extend bit31 */
    save64  $t0
    sra     $t0, $s1, 1             /* VR4300i barrel shifter: pulls bit 32 (0) into bit 31! */
    save64  $t0
    ori     $t1, $zero, 0x0020      /* 32 & 31 == 0! */
    srlv    $t0, $s1, $t1
    save64  $t0

    /* =====================================================================
     * 3003: 64-bit Multiply (DMULT, DMULTU) (12 words)
     * ===================================================================== */
    daddiu  $t1, $zero, -3
    load64  $t2, 0x40000000, 0x00000001
    dmult   $t1, $t2
    mfhi    $t3
    mflo    $t4
    save64  $t3
    save64  $t4

    load64  $t1, 0x80000000, 0x00000000  /* INT64_MIN */
    dmult   $t1, $t1
    mfhi    $t3
    mflo    $t4
    save64  $t3
    save64  $t4

    daddiu  $t1, $zero, -2          /* 0xFFFF_FFFF_FFFF_FFFE */
    daddiu  $t2, $zero, -1          /* 0xFFFF_FFFF_FFFF_FFFF */
    dmultu  $t1, $t2
    mfhi    $t3
    mflo    $t4
    save64  $t3
    save64  $t4

    /* =====================================================================
     * 3004: 32-bit Multiply & Divide (MULT, MULTU, DIV, DIVU) (14 words)
     * ===================================================================== */
    lui     $t1, 0x8000
    ori     $t1, $t1, 1             /* 0xFFFFFFFF_80000001 (-2147483647) */
    ori     $t2, $zero, 2
    mult    $t1, $t2
    mfhi    $t3
    mflo    $t4
    save64  $t3
    save64  $t4

    addiu   $t1, $zero, -1          /* 0xFFFFFFFF */
    multu   $t1, $t1                /* HI = sign_ext(0xFFFFFFFE), LO = 1 */
    mfhi    $t3
    mflo    $t4
    save64  $t3
    save64  $t4

    addiu   $t1, $zero, -7
    ori     $t2, $zero, 2
    div     $zero, $t1, $t2
    mflo    $t4
    mfhi    $t3
    save32  $t4                     /* -3 */
    save32  $t3                     /* -1 */

    lui     $t1, 0x8000             /* INT32_MIN */
    addiu   $t2, $zero, -1
    div     $zero, $t1, $t2         /* INT32_MIN / -1 -> LO=INT32_MIN, HI=0 */
    mflo    $t4
    mfhi    $t3
    save32  $t4
    save32  $t3

    lui     $t1, 0x8000
    ori     $t1, $t1, 1             /* 0x80000001 */
    ori     $t2, $zero, 2
    divu    $zero, $t1, $t2
    mflo    $t4
    mfhi    $t3
    save32  $t4                     /* 0x40000000 */
    save32  $t3                     /* 1 */

    /* =====================================================================
     * 3005: 64-bit Divide (DDIV, DDIVU) + INT64_MIN/-1 + DIV by 0 (16 words)
     * ===================================================================== */
    /* -1000000000003 = 0xFFFFFF17_2B5AEFFD, / 1000000000 (0x3B9ACA00) */
    load64  $t1, 0xFFFFFF17, 0x2B5AEFFD
    load64  $t2, 0x00000000, 0x3B9ACA00
    ddiv    $zero, $t1, $t2
    mflo    $t4
    mfhi    $t3
    save64  $t4                     /* -1000 = 0xFFFFFFFF_FFFFFC18 */
    save64  $t3                     /* -3    = 0xFFFFFFFF_FFFFFFFD */

    daddiu  $t1, $zero, -1          /* 0xFFFFFFFF_FFFFFFFF */
    load64  $t2, 0x00000001, 0x00000000
    ddivu   $zero, $t1, $t2
    mflo    $t4
    mfhi    $t3
    save64  $t4                     /* 0x00000000_FFFFFFFF */
    save64  $t3                     /* 0x00000000_FFFFFFFF */

    load64  $t1, 0x80000000, 0x00000000  /* INT64_MIN */
    daddiu  $t2, $zero, -1
    ddiv    $zero, $t1, $t2
    mflo    $t4
    mfhi    $t3
    save64  $t4                     /* 0x80000000_00000000 */
    save64  $t3                     /* 0 */

    ori     $t1, $zero, 5
    div     $zero, $t1, $zero       /* VR4300i: +5 / 0 -> LO=-1, HI=5 */
    mflo    $t4
    mfhi    $t3
    save32  $t4
    save32  $t3

    addiu   $t1, $zero, -5
    div     $zero, $t1, $zero       /* VR4300i: -5 / 0 -> LO=+1, HI=-5 */
    mflo    $t4
    mfhi    $t3
    save32  $t4
    save32  $t3

    /* =====================================================================
     * 3006: Unaligned 32-bit loads (LWL, LWR) at offsets 0..3 + 64-bit
     * sign-extension check with non-canonical seed (12 words)
     * ===================================================================== */
    lui     $s5, 0xA024
    lui     $t0, 0x89AB
    ori     $t0, $t0, 0xCDEF
    sw      $t0, 0($s5)
    load64  $s6, 0x12345678, 0x01020304

    /* LWL offsets 0, 1, 2, 3 -> save lo for 0..3, hi for 0 and 3 */
    or      $t0, $s6, $zero
    lwl     $t0, 0($s5)
    dsrl32  $t4, $t0, 0             /* hi(off 0) */
    save32  $t0                     /* lo(off 0) = 0x89ABCDEF */

    or      $t0, $s6, $zero
    lwl     $t0, 1($s5)
    save32  $t0                     /* lo(off 1) = 0xABCDEF04 */

    or      $t0, $s6, $zero
    lwl     $t0, 2($s5)
    save32  $t0                     /* lo(off 2) = 0xCDEF0304 */

    or      $t0, $s6, $zero
    lwl     $t0, 3($s5)
    dsrl32  $t5, $t0, 0             /* hi(off 3) */
    save32  $t0                     /* lo(off 3) = 0xEF020304 */
    save32  $t4                     /* hi(off 0) = 0xFFFFFFFF */
    save32  $t5                     /* hi(off 3) = 0xFFFFFFFF */

    /* LWR offsets 0, 1, 2, 3 -> save lo for 0..3, hi for 0 and 3 */
    or      $t0, $s6, $zero
    lwr     $t0, 0($s5)
    dsrl32  $t4, $t0, 0             /* hi(off 0) = 0x12345678 (VR4300i preserves upper 32b when off<3!) */
    save32  $t0                     /* lo(off 0) = 0x01020389 */

    or      $t0, $s6, $zero
    lwr     $t0, 1($s5)
    save32  $t0                     /* lo(off 1) = 0x010289AB */

    or      $t0, $s6, $zero
    lwr     $t0, 2($s5)
    save32  $t0                     /* lo(off 2) = 0x0189ABCD */

    or      $t0, $s6, $zero
    lwr     $t0, 3($s5)
    dsrl32  $t5, $t0, 0             /* hi(off 3) = 0xFFFFFFFF */
    save32  $t0                     /* lo(off 3) = 0x89ABCDEF */
    save32  $t4                     /* hi(off 0) = 0x12345678 */
    save32  $t5                     /* hi(off 3) = 0xFFFFFFFF */

    /* =====================================================================
     * 3007: Unaligned 32-bit stores (SWL, SWR at 0..3) + LDL/LDR (12 words)
     * ===================================================================== */
    lui     $t6, 0x5566
    ori     $t6, $t6, 0x7788        /* memory seed */
    lui     $t7, 0x1122
    ori     $t7, $t7, 0x3344        /* store value */

    .irp off, 0, 1, 2, 3
    sw      $t6, 16($s5)
    swl     $t7, (16 + \off)($s5)
    lw      $t0, 16($s5)
    save32  $t0
    .endr

    .irp off, 0, 1, 2, 3
    sw      $t6, 16($s5)
    swr     $t7, (16 + \off)($s5)
    lw      $t0, 16($s5)
    save32  $t0
    .endr

    /* LDL + LDR pair at offset 3 spanning two doublewords */
    lui     $t0, 0x0102
    ori     $t0, $t0, 0x0304
    sw      $t0, 32($s5)
    lui     $t0, 0x0506
    ori     $t0, $t0, 0x0708
    sw      $t0, 36($s5)
    lui     $t0, 0x090A
    ori     $t0, $t0, 0x0B0C
    sw      $t0, 40($s5)
    lui     $t0, 0x0D0E
    ori     $t0, $t0, 0x0F10
    sw      $t0, 44($s5)

    or      $t0, $zero, $zero
    ldl     $t0, 35($s5)            /* offset +3 */
    ldr     $t0, 42($s5)            /* offset +10 */
    save64  $t0                     /* 0x04050607_08090A0B */

    /* Single LDL at offset 5 with pre-seeded 64-bit reg */
    load64  $t0, 0xAA00BB11, 0xCC22DD33
    ldl     $t0, 37($s5)            /* offset +5: loads 06 07 08 into top 3 bytes */
    save64  $t0                     /* 0x06070811_CC22DD33 */

    /* =====================================================================
     * 3008: Unaligned 64-bit stores (SDL, SDR) (12 words)
     * ===================================================================== */
    load64  $s1, 0xF0F1F2F3, 0xF4F5F6F7  /* mem seed */
    load64  $s2, 0x11223344, 0x55667788  /* store val */

    sd      $s1, 64($s5)
    sdl     $s2, 67($s5)            /* offset 3 -> F0F1F211_22334455 */
    lw      $t0, 64($s5)
    lw      $t1, 68($s5)
    save32  $t0
    save32  $t1

    sd      $s1, 64($s5)
    sdl     $s2, 69($s5)            /* offset 5 -> F0F1F2F3_F4112233 */
    lw      $t0, 64($s5)
    lw      $t1, 68($s5)
    save32  $t0
    save32  $t1

    sd      $s1, 64($s5)
    sdr     $s2, 66($s5)            /* offset 2 -> 667788F3_F4F5F6F7 */
    lw      $t0, 64($s5)
    lw      $t1, 68($s5)
    save32  $t0
    save32  $t1

    sd      $s1, 64($s5)
    sdr     $s2, 69($s5)            /* offset 5 -> 33445566_7788F6F7 */
    lw      $t0, 64($s5)
    lw      $t1, 68($s5)
    save32  $t0
    save32  $t1

    /* Spanning SDL+SDR pair at offset +3 across 2 doublewords */
    lui     $t0, 0xAAAA
    ori     $t0, $t0, 0xAAAA
    sw      $t0, 80($s5)
    sw      $t0, 84($s5)
    lui     $t0, 0xBBBB
    ori     $t0, $t0, 0xBBBB
    sw      $t0, 88($s5)
    sw      $t0, 92($s5)
    load64  $t2, 0x01234567, 0x89ABCDEF
    sdl     $t2, 83($s5)            /* +3 */
    sdr     $t2, 90($s5)            /* +10 */
    lw      $t0, 80($s5)
    lw      $t1, 84($s5)
    lw      $t3, 88($s5)
    lw      $t4, 92($s5)
    save32  $t0                     /* 0xAAAAAA01 */
    save32  $t1                     /* 0x23456789 */
    save32  $t3                     /* 0xABCDEFBB */
    save32  $t4                     /* 0xBBBBBBBB */

    /* =====================================================================
     * 3009: Trapping arithmetic overflow (ADD, ADDI, SUB(BD), DADD, DADDI,
     * DSUB(BD)) -> ExcCode=12 (0x30), dest preserved, EPC/BD exact (12 words)
     * ===================================================================== */
    lui     $s7, 0xA03F
    ori     $s7, $s7, 0xE800

    /* 1. ADD (ordinary): 0x7FFFFFFF + 1 */
    lui     $t5, 0x7FFF
    ori     $t5, $t5, 0xFFFF
    ori     $t6, $zero, 1
    ovf_arm .Lovf_add_rec
.Lovf_add_epc:
    add     $s4, $t5, $t6
.Lovf_add_rec:
    ovf_record .Lovf_add_epc

    /* 2. ADDI (ordinary): 0x7FFFFFFF + 1 */
    ovf_arm .Lovf_addi_rec
.Lovf_addi_epc:
    addi    $s4, $t5, 1
.Lovf_addi_rec:
    ovf_record .Lovf_addi_epc

    /* 3. SUB (branch delay slot!): 0x80000000 - 1 */
    lui     $t5, 0x8000
    ori     $t6, $zero, 1
    ovf_arm .Lovf_sub_rec
.Lovf_sub_epc:
    beq     $zero, $zero, .Lovf_sub_rec
    sub     $s4, $t5, $t6
.Lovf_sub_rec:
    ovf_record .Lovf_sub_epc

    /* 4. DADD (ordinary): 0x7FFF_FFFF_FFFF_FFFF + 1 */
    load64  $t5, 0x7FFFFFFF, 0xFFFFFFFF
    ori     $t6, $zero, 1
    ovf_arm .Lovf_dadd_rec
.Lovf_dadd_epc:
    dadd    $s4, $t5, $t6
.Lovf_dadd_rec:
    ovf_record .Lovf_dadd_epc

    /* 5. DADDI (ordinary): 0x7FFF_FFFF_FFFF_FFFF + 1 */
    ovf_arm .Lovf_daddi_rec
.Lovf_daddi_epc:
    daddi   $s4, $t5, 1
.Lovf_daddi_rec:
    ovf_record .Lovf_daddi_epc

    /* 6. DSUB (branch delay slot!): 0x8000_0000_0000_0000 - 1 */
    load64  $t5, 0x80000000, 0x00000000
    ori     $t6, $zero, 1
    ovf_arm .Lovf_dsub_rec
.Lovf_dsub_epc:
    beq     $zero, $zero, .Lovf_dsub_rec
    dsub    $s4, $t5, $t6
.Lovf_dsub_rec:
    ovf_record .Lovf_dsub_epc

    /* Restore callee-saved registers and return */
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
probe_alu64_end:
