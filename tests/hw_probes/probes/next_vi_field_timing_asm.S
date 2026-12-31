/* Same five-instruction wait body as the original timing fixture. */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .globl probe_vi_field_timing
    .globl probe_vi_field_timing_end

    .macro field_case name, insn:vararg
    .balign 32
\name:
    lui   $t3, 0xa440
    ori   $t5, $zero, 512
    move  $t0, $zero
    dmtc1 $zero, $f0
    lui   $t1, 0x3f80
    .word 0x44890800                 /* mtc1 t1, f1 with FR=1 */
    ori   $t2, $zero, 1
    nop
1:  lw    $t6, 16($t3)
    sync
    bne   $t6, $zero, 1b
    nop
    mfc0  $t8, $9
    nop
    nop
    nop
2:  \insn
    lw    $t6, 16($t3)
    sync
    bne   $t6, $t5, 2b
    addiu $t0, $t0, 1
    mfc0  $t9, $9
    sw    $t0, 0($a0)
    subu  $t9, $t9, $t8
    jr    $ra
    sw    $t9, 4($a0)
    .endm

    .balign 32
probe_vi_field_timing:
    bne   $a1, $zero, .Lcheck_div
    nop
    b     .Lcpu
    nop
.Lcheck_div:
    ori   $t0, $zero, 1
    beq   $a1, $t0, .Labs
    nop
    b     .Ldiv
    nop

    field_case .Lcpu, addu $t1, $t1, $t2
    field_case .Labs, abs.d $f0, $f0
    field_case .Ldiv, .word 0x46010003 /* div.s f0, f0, f1 */

    .balign 16
probe_vi_field_timing_end:
