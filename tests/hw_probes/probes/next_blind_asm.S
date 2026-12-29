/* Equal length AI order holdout. Nintendo SDK 5.2 rcp.h 609-658.
 * https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
 * Stereo 16-bit square waves and zeros in uncached RDRAM PA 0x2a0000
 * through 0x2a33ff. No command ends exactly on an 8 KiB boundary.
 * Audio routing and timing remain UNPINNED. Only an independent capture
 * can distinguish which samples played after a write to a full queue.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_blind
    .globl probe_blind_end

    /* Alternate +8192 and -8192 stereo frames after each half period.
     * Re-read every frame against the corresponding bit in the sample
     * index, retaining the OR of all errors. */
    .macro tone half, row
    lui   $t3, 0x2000
    ori   $t3, $t3, 0x2000
    lui   $t4, 0xc000
    ori   $t4, $t4, 0xc000
    ori   $t5, $zero, (256 / \half)
    or    $t6, $t3, $zero
1:  ori   $t7, $zero, \half
2:  sw    $t6, 0($t2)
    addiu $t7, $t7, -1
    bne   $t7, $zero, 2b
    addiu $t2, $t2, 4
    xor   $t6, $t6, $t4
    ori   $t7, $zero, \half
3:  sw    $t6, 0($t2)
    addiu $t7, $t7, -1
    bne   $t7, $zero, 3b
    addiu $t2, $t2, 4
    addiu $t5, $t5, -1
    bne   $t5, $zero, 1b
    xor   $t6, $t6, $t4
    sync
    or    $t5, $zero, $zero
    or    $t6, $zero, $zero
    addiu $t2, $t2, -2048
4:  lw    $t7, 0($t2)
    andi  $t8, $t5, \half
    sltu  $t8, $zero, $t8
    subu  $t8, $zero, $t8
    and   $t8, $t8, $t4
    xor   $t8, $t8, $t3
    xor   $t7, $t7, $t8
    or    $t6, $t6, $t7
    addiu $t5, $t5, 1
    sltiu $t8, $t5, 512
    bne   $t8, $zero, 4b
    addiu $t2, $t2, 4
    sw    $t6, (4 * \row)($v0)
    .endm

    .macro status row
    lw    $t3, 12($t0)
    and   $t3, $t3, $t4
    sw    $t3, (4 * \row)($a0)
    .endm

    .macro irq row
    lw    $t3, 8($t1)
    andi  $t3, $t3, 4
    sw    $t3, (4 * \row)($a0)
    .endm

    .macro queue addr, size
    sw    \addr, 0($t0)
    ori   $t3, $zero, \size
    sw    $t3, 4($t0)
    .endm

    /* Limit each wait to 1,048,576 status reads. Preserve the ordinal
     * of the failed wait in the preflight word, then stop the DMA. */
    .macro wait mask, row
    addiu $t9, $t9, 1
    lui   $t5, 16
1:  lw    $t3, 12($t0)
    and   $t6, $t3, \mask
    beq   $t6, $zero, 2f
    addiu $t5, $t5, -1
    bne   $t5, $zero, 1b
    nop
    b     .Lstop
    nop
2:  and   $t3, $t3, $t4
    sw    $t3, (4 * \row)($a0)
    .endm

probe_blind:
    or    $v0, $a0, $zero
    lui   $t0, 0xa450
    lui   $t1, 0xa430
    lui   $t2, 0xa02a
    tone  32, 4                     /* Marker, nominal 500 Hz */
    tone  16, 5                     /* A, nominal 1 kHz */
    tone   8, 6                     /* B, nominal 2 kHz */
    ori   $t5, $zero, 1280
    lui   $t2, 0xa02a
    ori   $t2, $t2, 0x2000
1:  sw    $zero, 0($t2)
    addiu $t5, $t5, -1
    bne   $t5, $zero, 1b
    addiu $t2, $t2, 4
    sync
    ori   $t5, $zero, 1280
    or    $t6, $zero, $zero
2:  lw    $t3, -5120($t2)
    or    $t6, $t6, $t3
    addiu $t5, $t5, -1
    bne   $t5, $zero, 2b
    addiu $t2, $t2, 4
    sw    $t6, 12($v0)

    lui   $t4, 0xc000
    ori   $t4, $t4, 1
    lui   $t7, 0x8000
    ori   $t7, $t7, 1
    lui   $t2, 0x002a
    or    $t9, $zero, $zero
    sw    $zero, 8($t0)
    sw    $zero, 12($t0)
    wait  $t4, 1
    irq   2
    ori   $t3, $zero, 1519
    sw    $t3, 16($t0)
    ori   $t3, $zero, 15
    sw    $t3, 20($t0)
    ori   $t3, $zero, 1
    sw    $t3, 8($t0)
    or    $t8, $zero, $zero
    /* Each low pair of bits encodes a trial. Bit 0 selects B over A
     * and bit 1 submits a third buffer with the opposite frequency.
     * Save classifications independently before consulting the key. */
    ori   $a3, $zero, 0x89ce
    addiu $a0, $v0, 40
.Lsilence:
    ori   $t3, $t2, 0x2000
    queue $t3, 5120
    status 0
    wait  $t4, 1
    sw    $zero, 12($t0)
    irq   2
    xori  $t3, $t8, 6
    beq   $t3, $zero, .Ldone
    nop

    /* Consume the next trial descriptor. */
    andi  $t3, $a3, 1
    sll   $t3, $t3, 11
    addiu $a1, $t3, 2048
    or    $a1, $a1, $t2
    xori  $a2, $a1, 0x1800
    andi  $t3, $a3, 2
    bne   $t3, $zero, .Lstart
    srl   $a3, $a3, 2
    or    $a2, $zero, $zero
.Lstart:
    queue $t2, 2048
    status 3
    irq   4
    queue $a1, 2048
    status 5
    beq   $a2, $zero, .Lafter
    nop
    queue $a2, 2048
.Lafter:
    status 6
    sw    $zero, 12($t0)
    irq   7
    wait  $t7, 8
    lw    $t3, 4($t0)
    sltu  $t3, $zero, $t3
    sw    $t3, 36($a0)
    irq   10
    sw    $zero, 12($t0)
    irq   11
    wait  $t4, 12
    irq   13
    /* Keep the result block blind. Check the submitted addresses here,
     * without publishing a per-trial pointer or the number submitted. */
    ori   $t5, $t2, 0x800
    ori   $t6, $t2, 0x1000
    xor   $t5, $t5, $a1
    xor   $t6, $t6, $a1
    sltiu $t5, $t5, 1
    sltiu $t6, $t6, 1
    or    $t3, $t5, $t6
    sw    $t3, 56($a0)
    xor   $t3, $a1, $a2
    xori  $t3, $t3, 0x1800
    sltiu $t3, $t3, 1
    sltiu $t6, $a2, 1
    or    $t3, $t3, $t6
    sw    $t3, 60($a0)
    sw    $zero, 12($t0)
    addiu $t8, $t8, 1
    sltiu $t3, $t8, 6
    bne   $t3, $zero, .Lsilence
    addiu $a0, $a0, 64
    b     .Lsilence
    addiu $a0, $v0, 28              /* Trailing silence control */
.Ldone:
    xori  $t3, $a3, 8
    bne   $t3, $zero, .Lstop
    ori   $t9, $zero, 255
    lui   $t9, 0x424c
    ori   $t9, $t9, 0x4431
.Lstop:
    sw    $zero, 8($t0)
    sw    $zero, 12($t0)
    sync
    jr    $ra
    sw    $t9, 0($v0)
probe_blind_end:
