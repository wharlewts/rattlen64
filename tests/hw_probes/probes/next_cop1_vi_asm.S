/* Count loops with matched instruction layout and a single VI-load contrast. */
#ifdef COP1_VI_EXTENDED
#define PROBE probe_cop1_vi_extended
#define PROBE_END probe_cop1_vi_extended_end
#else
#define PROBE probe_cop1_vi
#define PROBE_END probe_cop1_vi_end
#endif
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl PROBE
    .globl PROBE_END

    .macro measure fn, slot
    jal   \fn
    ori   $a1, $zero, 64
    jal   \fn
    ori   $a1, $zero, 64
    sw    $v0, \slot($s0)
    .endm

PROBE:
    addiu $sp, $sp, -16
    sw    $ra, 12($sp)
    sw    $s0, 8($sp)
    cfc1  $t0, $31
    sw    $t0, 4($sp)
    move  $s0, $a0
    ctc1  $zero, $31
    lui   $t0, 0x3fc0
    mtc1  $t0, $f2                     /* 1.5 */
    lui   $t0, 0x3fa0
    mtc1  $t0, $f4                     /* 1.25 */
    lui   $t0, 0x4000
    mtc1  $t0, $f8                     /* 2.0 */
#ifdef COP1_VI_EXTENDED
    mtc1  $zero, $f0
    lui   $t0, 0x3f80
    mtc1  $t0, $f10                   /* 1.0 for fixture early-outs */
#endif
    lui   $a2, 0xa440
    lw    $t0, 0($a2)
    sw    $t0, 0($sp)
    sw    $zero, 0($a2)                /* No scanout DMA during either arm. */
    nop
    nop

    measure .Lnop_no, 0
    measure .Lnop_vi, 4
    measure .Labs_no, 8
    measure .Labs_vi, 12
    measure .Ladd_no, 16
    measure .Ladd_vi, 20
    measure .Lmul_no, 24
    measure .Lmul_vi, 28
    measure .Lpow_no, 32
    measure .Lpow_vi, 36
    measure .Ldiv_no, 40
    measure .Ldiv_vi, 44
    measure .Lsqrt_no, 48
    measure .Lsqrt_vi, 52
    measure .Lcvt_no, 56
    measure .Lcvt_vi, 60
#ifdef COP1_VI_EXTENDED
    measure .Lmulzero_no, 64
    measure .Lmulzero_vi, 68
    measure .Ldivzero_no, 72
    measure .Ldivzero_vi, 76
    measure .Lsqrtzero_no, 80
    measure .Lsqrtzero_vi, 84
#endif

    lw    $t0, 0($sp)
    sw    $t0, 0($a2)
    lw    $t0, 4($sp)
    nop
    ctc1  $t0, $31
    lw    $s0, 8($sp)
    lw    $ra, 12($sp)
    addiu $sp, $sp, 16
    jr    $ra
    nop

    /* Keep CP0 Count and the five measured instructions in the first
       cache line. Run warm-up and measured calls at the same address. */
    .macro kernel name, read, insn:vararg
    .balign 32
\name:
    mfc0  $t8, $9
    nop
1:  \insn
    .if \read
    lw    $t0, 16($a2)
    .else
    nop
    .endif
    sync
    addiu $a1, $a1, -1
    bne   $a1, $zero, 1b
    nop
    mfc0  $t9, $9
    nop
    jr    $ra
    subu  $v0, $t9, $t8
    .endm

    kernel .Lnop_no,  0, nop
    kernel .Lnop_vi,  1, nop
    kernel .Labs_no,  0, abs.s $f6, $f2
    kernel .Labs_vi,  1, abs.s $f6, $f2
    kernel .Ladd_no,  0, add.s $f6, $f2, $f4
    kernel .Ladd_vi,  1, add.s $f6, $f2, $f4
    kernel .Lmul_no,  0, mul.s $f6, $f2, $f4
    kernel .Lmul_vi,  1, mul.s $f6, $f2, $f4
    kernel .Lpow_no,  0, mul.s $f6, $f2, $f8
    kernel .Lpow_vi,  1, mul.s $f6, $f2, $f8
    kernel .Ldiv_no,  0, div.s $f6, $f2, $f4
    kernel .Ldiv_vi,  1, div.s $f6, $f2, $f4
    kernel .Lsqrt_no, 0, sqrt.s $f6, $f2
    kernel .Lsqrt_vi, 1, sqrt.s $f6, $f2
    kernel .Lcvt_no,  0, cvt.w.s $f6, $f2
    kernel .Lcvt_vi,  1, cvt.w.s $f6, $f2

#ifdef COP1_VI_EXTENDED
    kernel .Lmulzero_no,  0, mul.s $f0, $f0, $f10
    kernel .Lmulzero_vi,  1, mul.s $f0, $f0, $f10
    kernel .Ldivzero_no,  0, div.s $f0, $f0, $f10
    kernel .Ldivzero_vi,  1, div.s $f0, $f0, $f10
    kernel .Lsqrtzero_no, 0, sqrt.s $f0, $f0
    kernel .Lsqrtzero_vi, 1, sqrt.s $f0, $f0
#endif

PROBE_END:
