/* Paired register probes. Raw binary32/binary64 only.
 * NEC VR4300 User's Manual, COP0 and COP1 register transfers.
 * https://n64brew.dev/wiki/COP1
 * Boot sets FR=1, CU1=1, IE=0 and IM=0. All snapshots precede logging.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .macro result offset
    mfc1    $t0, $f6
    nop
    sw      $t0, \offset($a0)
    .endm
    .macro csr offset
    cfc1    $t0, $31
    nop
    sw      $t0, \offset($a0)
    .endm
    .macro rounding rm, offset
    ori     $t0, $zero, \rm
    ctc1    $t0, $31
    nop
    nop
    cvt.w.s $f6, $f18
    result  \offset
    csr     (\offset + 4)
    .endm

    .balign 16
    .globl probe_fp
    .globl probe_fp_end
probe_fp:
    cfc1    $t0, $0
    nop
    sw      $t0, 0($a0)
    ctc1    $zero, $31
    lui     $t0, 0x3fc0
    mtc1    $t0, $f2
    lui     $t0, 0x4000
    mtc1    $t0, $f4
    lui     $t0, 0x4080
    mtc1    $t0, $f8
    addiu   $t0, $zero, -7
    mtc1    $t0, $f10
    mtc1    $zero, $f14
    lui     $t0, 0x8000
    mtc1    $t0, $f16
    lui     $t0, 0x4020
    mtc1    $t0, $f18

    /* T24: 1.5 and 2.0, then sqrt(4) and no FP exceptions. */
    add.s   $f6, $f2, $f4
    result  4
    sub.s   $f6, $f2, $f4
    result  8
    mul.s   $f6, $f2, $f4
    result  12
    div.s   $f6, $f2, $f4
    result  16
    sqrt.s  $f6, $f8
    result  20
    csr     24

    /* T25: exact -7 conversions, both halves of -7.0D, 1.5S roundtrip. */
    cvt.s.w $f6, $f10
    result  28
    cvt.d.w $f12, $f10
    dmfc1   $t0, $f12
    nop
    dsrl32  $t1, $t0, 0
    sw      $t1, 32($a0)
    sw      $t0, 36($a0)
    cvt.w.d $f6, $f12
    result  40
    cvt.d.s $f12, $f2
    dmfc1   $t0, $f12
    nop
    dsrl32  $t1, $t0, 0
    sw      $t1, 44($a0)
    cvt.s.d $f6, $f12
    result  48

    /* T26: set, clear, set, clear the condition bit. */
    c.lt.s  $f2, $f4
    csr     52
    c.le.s  $f4, $f2
    csr     56
    c.eq.s  $f14, $f16
    csr     60
    c.lt.s  $f16, $f14
    csr     64

    /* T27: signed zeros. */
    neg.s   $f6, $f14
    result  68
    abs.s   $f6, $f16
    result  72
    mul.s   $f6, $f16, $f4
    result  76
    div.s   $f6, $f16, $f4
    result  80
    mov.s   $f6, $f16
    result  84

    /* T28: 2.5 to integer under each RM, then masked divide-by-zero.
     * An exact ADD clears the cause, the sticky flag lasts until CTC1. */
    rounding 0, 88
    rounding 1, 96
    rounding 2, 104
    rounding 3, 112
    ctc1    $zero, $31
    nop
    nop
    div.s   $f6, $f4, $f14
    result  120
    csr     124
    add.s   $f6, $f2, $f4
    csr     128
    ctc1    $zero, $31
    nop
    nop
    csr     132

    /* T29: IE and IM are clear. Read Compare, IP7, then both software
     * pending bits before and after clearing. No Count timing prediction. */
    mfc0    $t0, $12
    nop
    andi    $t0, $t0, 0xff01
    sw      $t0, 136($a0)
    lui     $t0, 0x7000
    ori     $t0, $t0, 0x1234
    mtc0    $t0, $11
    nop
    nop
    nop
    mfc0    $t0, $11
    mfc0    $t1, $13
    sw      $t0, 140($a0)
    andi    $t1, $t1, 0x8000
    sw      $t1, 144($a0)
    ori     $t0, $zero, 0x300
    mtc0    $t0, $13
    nop
    nop
    nop
    mfc0    $t1, $13
    nop
    andi    $t1, $t1, 0x300
    sw      $t1, 148($a0)
    mtc0    $zero, $13
    nop
    nop
    nop
    mfc0    $t1, $13
    nop
    andi    $t1, $t1, 0x300
    sw      $t1, 152($a0)
    jr      $ra
    nop
probe_fp_end:
