/* MI source enable, software SP interrupt and Cause.IP2 visibility.
 * No elapsed-time assumption. Run each NOP trial three times after one
 * I-cache invalidation. The last two executions are same-site repeats.
 * https://n64brew.dev/wiki/Reality_Signal_Processor/Interface
 * https://n64brew.dev/wiki/MIPS_Interface
 * https://n64brew.dev/wiki/VR4300
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_fine
    .globl probe_fine_end

probe_fine:
    or    $t9, $ra, $zero
    lui   $t0, 0xa404
    lui   $t4, 0xa430
    lui   $t7, 0x4649
    ori   $t7, $t7, 0x4e31
    sw    $t7, 0($a0)
    lui   $a1, 0x8000
    ori   $a1, $a1, 0x1100
    .rept 26
    .irp offset,0,32,64,96,128,160,192,224,256,288
    cache 0x10, \offset($a1)
    .endr
    sync
    jalr  $ra, $a1
    nop
    sw    $v0, 4($a0)
    jalr  $ra, $a1
    nop
    sw    $v0, 8($a0)
    jalr  $ra, $a1
    nop
    sw    $v0, 12($a0)
    addiu $a0, $a0, 12
    addiu $a1, $a1, 320
    .endr
    jr    $t9
    nop

    .macro trial n, gap, offset
    .org probe_fine + 0xa70 + (\n * 320), 0
    ori   $t7, $zero, 0xae
    sw    $t7, 16($t0)            /* halt, acknowledge SP */
    ori   $t7, $zero, 0x556
    sw    $t7, 12($t4)            /* enable SP alone */
    lw    $t8, 12($t4)
    ori   $t7, $zero, 16
    sw    $t7, 16($t0)
    lw    $t8, 8($t4)             /* order SP assertion before sample */
    .rept 7 + (\offset - 8) / 4
    nop
    .endr
    mfc0  $t1, $13
    nop
    ori   $t7, $zero, 1
    sw    $t7, 12($t4)
    .rept \gap
    nop
    .endr
    mfc0  $t8, $13
    nop
    lw    $t2, 8($t4)
    lw    $t3, 12($t4)
    nop
    nop
    mfc0  $t5, $13
    nop
    ori   $t7, $zero, 8
    sw    $t7, 16($t0)            /* acknowledge before repeating */
    andi  $v0, $t8, 0x400
    andi  $t1, $t1, 0x400
    srl   $t1, $t1, 1
    or    $v0, $v0, $t1
    andi  $t5, $t5, 0x400
    sll   $t5, $t5, 1
    or    $v0, $v0, $t5
    andi  $t2, $t2, 1
    or    $v0, $v0, $t2
    andi  $t3, $t3, 0x3f
    sll   $t3, $t3, 1
    jr    $ra
    or    $v0, $v0, $t3
    .endm

    .macro sweep n, gap
    trial \n,       \gap,  8
    trial (\n + 1), \gap, 28
    .endm

    /* Gaps 4, 8 and 16 have the same subroutine PCs as next_gap. */
    sweep  0,  5
    sweep  2,  6
    sweep  4,  7
    sweep  6,  9
    sweep  8, 10
    sweep 10, 11
    sweep 12, 12
    sweep 14, 13
    sweep 16,  4
    sweep 18, 14
    sweep 20,  8
    sweep 22, 15
    sweep 24, 16
probe_fine_end:
