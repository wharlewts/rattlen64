/* Synthetic COP1 model boundary regressions, FR=1. No hardware verdict.
 * https://n64brew.dev/wiki/COP1
 * Before each operation set FS, EV and RM and clear prior flags/causes.
 * Store raw result (double high then low) followed by the entire FCSR.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3

    .macro load64 fd, hi, lo
    lui     $t0, ((\hi >> 16) & 0xffff)
    ori     $t0, $t0, (\hi & 0xffff)
    dsll32  $t0, $t0, 0
    lui     $t1, ((\lo >> 16) & 0xffff)
    ori     $t1, $t1, (\lo & 0xffff)
    dsll32  $t1, $t1, 0
    dsrl32  $t1, $t1, 0
    or      $t0, $t0, $t1
    dmtc1   $t0, \fd
    .endm

    .macro sweep op, wide, ahi, alo, bhi, blo
    load64  $f2, \ahi, \alo
    load64  $f4, \bhi, \blo
    .irp rm, 0, 1, 2, 3
    ori     $t0, $t3, (0x0800 | \rm)
    ctc1    $t0, $31
    nop
    nop
    \op     $f6, $f2, $f4
    nop
    nop
    dmfc1   $t0, $f6
    cfc1    $t1, $31
    nop
    .if \wide
    dsrl32  $t2, $t0, 0
    sw      $t2, 0($a0)
    addiu   $a0, $a0, 4
    .endif
    sw      $t0, 0($a0)
    sw      $t1, 4($a0)
    addiu   $a0, $a0, 8
    .endr
    .endm

    .balign 16
    .globl probe_edge
    .globl probe_edge_end
probe_edge:
    cfc1    $t0, $0
    nop
    sw      $t0, 0($a0)
    addiu   $a0, $a0, 4
    lui     $t3, 0x0100

    /* 1050-51: last fraction of biased exponent 25, first of 26. */
    sweep add.s, 0, 0, 0x0cffffff, 0, 0x8cffffff
    sweep add.s, 0, 0, 0x8cffffff, 0, 0x0cffffff
    sweep add.s, 0, 0, 0x0d000000, 0, 0x8d000000
    sweep add.s, 0, 0, 0x8d000000, 0, 0x0d000000
    /* 1052-53: same adjacent pair at biased exponents 57 and 58. */
    sweep add.d, 1, 0x039fffff, 0xffffffff, 0x839fffff, 0xffffffff
    sweep add.d, 1, 0x839fffff, 0xffffffff, 0x039fffff, 0xffffffff
    sweep add.d, 1, 0x03a00000, 0, 0x83a00000, 0
    sweep add.d, 1, 0x83a00000, 0, 0x03a00000, 0
    /* 1054-55: +/- minimum normal times the predecessor of one. */
    sweep mul.s, 0, 0, 0x00800000, 0, 0x3f7fffff
    sweep mul.s, 0, 0, 0x80800000, 0, 0x3f7fffff
    sweep mul.d, 1, 0x00100000, 0, 0x3fefffff, 0xffffffff
    sweep mul.d, 1, 0x80100000, 0, 0x3fefffff, 0xffffffff
    ctc1    $zero, $31
    nop
    nop
    jr      $ra
    nop
probe_edge_end:
