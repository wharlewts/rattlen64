/* One observation per DMA before cleanup. Arguments:
 * RDRAM address, length minus one, Count deadline, read source (0 PI, 1 MI).
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_pi_edge
    .globl probe_pi_edge_end

probe_pi_edge:
    lui   $t0, 0xa460
    lui   $t2, 0xa430
    lw    $t3, 16($t0)
    andi  $t3, $t3, 7
    bne   $t3, $zero, fail_edge
    ori   $t4, $zero, 2
    sw    $t4, 16($t0)
    lw    $t3, 8($t2)
    andi  $t3, $t3, 16
    bne   $t3, $zero, fail_edge
    nop
    sw    $a0, 0($t0)
    lui   $t4, 0x1001
    sw    $t4, 4($t0)

    /* Select register before trigger. Both variants use one identical load. */
    bne   $a3, $zero, 1f
    nop
    addiu $t1, $t0, 16
    b     2f
    ori   $v1, $zero, 3
1:  addiu $t1, $t2, 8
    ori   $v1, $zero, 16
2:  ori   $t7, $zero, 128
    mfc0  $t5, $9
    sw    $a1, 12($t0)
    mfc0  $t6, $9
3:  mfc0  $t8, $9
    nop
    subu  $t8, $t8, $t5
    sltu  $t8, $t8, $a2
    beq   $t8, $zero, 4f
    addiu $t7, $t7, -1
    bne   $t7, $zero, 3b
    nop
    b     fail_edge
    nop
4:  mfc0  $t8, $9
    lw    $v0, 0($t1)
    mfc0  $t9, $9
    and   $v0, $v0, $v1
    sltu  $v0, $zero, $v0          /* PI busy or MI.PI pending */
    subu  $t6, $t6, $t5
    subu  $t8, $t8, $t5
    subu  $t9, $t9, $t5
    sltiu $a0, $t9, 1023
    beq   $a0, $zero, fail_edge
    sll   $v0, $v0, 30
    sll   $t6, $t6, 20
    sll   $t8, $t8, 10
    or    $v0, $v0, $t6
    or    $v0, $v0, $t8
    or    $v0, $v0, $t9

    /* Drain outside the timed interval before touching the PI again. */
    ori   $t7, $zero, 128
5:  lw    $t3, 16($t0)
    andi  $t4, $t3, 4
    bne   $t4, $zero, fail_edge
    andi  $t3, $t3, 3
    lw    $t4, 8($t2)
    andi  $t4, $t4, 16
    xori  $t4, $t4, 16
    or    $t3, $t3, $t4
    beq   $t3, $zero, 6f
    addiu $t7, $t7, -1
    bne   $t7, $zero, 5b
    nop
    b     fail_edge
    nop
6:  jr    $ra
    nop
fail_edge:
    jr    $ra
    addiu $v0, $zero, -1
probe_pi_edge_end:
