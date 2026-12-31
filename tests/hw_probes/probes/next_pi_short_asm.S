/* Four arguments: RDRAM physical address, length minus one, read order, out[2].
 * The DMA source is the mkz64.py sentinel at 0x10010000. Count is sampled
 * after each load. First and last samples bound what is visible at bus
 * service; neither is an exact edge timestamp inside an MMIO instruction.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_pi_short
    .globl probe_pi_short_end

    .macro measure irq_first
    mfc0  $a2, $9                  /* before trigger */
    sw    $a0, 12($t0)             /* cart -> RDRAM only */
    mfc0  $v1, $9                  /* immediately after trigger */
    nop
    subu  $v1, $v1, $a2
1:
    .if \irq_first
    lw    $v0, 8($t1)              /* MI pending */
    mfc0  $t3, $9
    lw    $t2, 16($t0)             /* PI status */
    mfc0  $t4, $9
    .else
    lw    $t2, 16($t0)
    mfc0  $t4, $9
    lw    $v0, 8($t1)
    mfc0  $t3, $9
    .endif
    andi  $a0, $t2, 4
    bne   $a0, $zero, fail
    andi  $t2, $t2, 3
    subu  $t4, $t4, $a2
    subu  $t3, $t3, $a2
    bne   $t7, $a1, 3f             /* preserve first idle */
    nop
    beq   $t2, $zero, 2f
    nop
    b     3f
    move  $t6, $t4                 /* last busy */
2:  move  $t7, $t4                 /* first idle */
3:  bne   $t9, $a1, 5f
    andi  $v0, $v0, 16
    bne   $v0, $zero, 4f
    nop
    b     5f
    move  $t8, $t3                 /* last MI.PI clear */
4:  move  $t9, $t3                 /* first MI.PI set */
5:  bne   $t7, $a1, 6f
    addiu $t5, $t5, 1
    b     7f
    nop
6:  bne   $t9, $a1, complete
    nop
7:  sltiu $a0, $t5, 64
    bne   $a0, $zero, 1b
    nop
    b     fail
    nop
    .endm

probe_pi_short:
    lui   $t0, 0xa460
    lui   $t1, 0xa430
    lw    $t2, 16($t0)
    andi  $t2, $t2, 7
    bne   $t2, $zero, fail         /* no triggers while busy/error */
    ori   $t3, $zero, 2
    sw    $t3, 16($t0)             /* acknowledge old interrupt */
    lw    $t2, 8($t1)
    andi  $t2, $t2, 16
    bne   $t2, $zero, fail          /* posted ack must be visible before trigger */
    nop
    sw    $a0, 0($t0)
    lui   $t3, 0x1001
    sw    $t3, 4($t0)
    move  $t5, $zero
    ori   $t6, $zero, 1023
    move  $t7, $t6
    move  $t8, $t6
    move  $t9, $t6
    move  $a0, $a1                 /* preserve trigger value */
    ori   $a1, $zero, 1023
    bne   $a2, $zero, irq_first
    nop
    measure 0
irq_first:
    measure 1
complete:
    or    $a0, $v1, $t7
    or    $a0, $a0, $t9
    srl   $a0, $a0, 10
    bne   $a0, $zero, fail
    sll   $v1, $v1, 20
    sll   $t6, $t6, 10
    or    $v1, $v1, $t6
    or    $v1, $v1, $t7
    sll   $t8, $t8, 20
    sll   $t9, $t9, 10
    or    $t8, $t8, $t9
    or    $t8, $t8, $t5
    sw    $v1, 0($a3)
    jr    $ra
    sw    $t8, 4($a3)
fail:
    addiu $v0, $zero, -1
    sw    $v0, 0($a3)
    jr    $ra
    sw    $v0, 4($a3)
probe_pi_short_end:
