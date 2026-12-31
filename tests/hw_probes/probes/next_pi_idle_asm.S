/* Measure one idle MMIO read (or integer control) from Count to Count.
 * Arguments: address or zero for control, value mask. No PI writes.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_pi_idle
    .globl probe_pi_idle_end

probe_pi_idle:
    beq   $a0, $zero, 1f
    nop
    mfc0  $t0, $9
    lw    $v0, 0($a0)
    mfc0  $t1, $9
    b     2f
    and   $v0, $v0, $a1
1:  mfc0  $t0, $9
    addu  $v0, $zero, $zero
    mfc0  $t1, $9
    nop
2:  subu  $t1, $t1, $t0
    sll   $t1, $t1, 8
    jr    $ra
    or    $v0, $v0, $t1
probe_pi_idle_end:
