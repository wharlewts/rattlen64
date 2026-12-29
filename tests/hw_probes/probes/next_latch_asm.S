/* Full FIFO address latch controls. Nintendo SDK 5.2 rcp.h 609-658.
 * https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
 * Stereo 16-bit square waves and zeros in uncached RDRAM PA 0x2a0000
 * through 0x2e33ff. No command ends exactly on an 8 KiB boundary.
 * Audio routing and timing remain UNPINNED. Only an independent capture
 * can distinguish which samples played after a write to a full queue.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_latch
    .globl probe_latch_end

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

probe_latch:
    or    $v0, $a0, $zero
    lui   $t0, 0xa450
    lui   $t1, 0xa430
    lui   $t2, 0xa02a
    ori   $t2, $t2, 0x3400
    /* Keep the region beyond our signals quiet even if a zero length
     * behaves as a maximum transfer. No timing assertions on this case. */
    lui   $t5, 1
1:  sw    $zero, 0($t2)
    addiu $t5, $t5, -1
    bne   $t5, $zero, 1b
    addiu $t2, $t2, 4
    sync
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

    /* 2101/2 queue marker and A/B. 2103/4 also write B/A's address
     * while full. 2105/6 add a zero LEN write immediately afterwards. */
    andi  $t3, $t8, 1
    sll   $t3, $t3, 11
    addiu $a1, $t3, 2048
    or    $a1, $a1, $t2
    xori  $a2, $a1, 0x1800
    sltiu $t3, $t8, 2
    beq   $t3, $zero, .Lstart
    nop
    or    $a2, $zero, $zero
.Lstart:
    mfc0  $a3, $9
    queue $t2, 2048
    status 3
    irq   4
    queue $a1, 2048
    status 5
    bne   $t3, $t4, .Lnotfull
    nop
    beq   $a2, $zero, .Lafter
    sltiu $t6, $t8, 4
    bne   $t6, $zero, .Lafter
    sw    $a2, 0($t0)
    sw    $zero, 4($t0)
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
    sw    $a1, 56($a0)
    sw    $a2, 60($a0)
    sw    $zero, 12($t0)
    /* Prevent an early drain from advancing the next marker. The
     * nominal NTSC duration of 1,024 stereo frames is 1,498,711 Count
     * ticks rounded down. This lower bound does not hide a long drain.
     * At most 524,288 reads per guard. Count is free-running. */
    lui   $t6, 0x16
    ori   $t6, $t6, 0xde57
    lui   $t5, 8
3:  mfc0  $t3, $9
    nop
    subu  $t3, $t3, $a3
    sltu  $t3, $t3, $t6
    beq   $t3, $zero, 4f
    addiu $t5, $t5, -1
    bne   $t5, $zero, 3b
    nop
    b     .Lstop
    ori   $t9, $zero, 255
4:  addiu $t8, $t8, 1
    sltiu $t3, $t8, 6
    bne   $t3, $zero, .Lsilence
    addiu $a0, $a0, 64
    b     .Lsilence
    addiu $a0, $v0, 28              /* Trailing silence control */
.Lnotfull:
    b     .Lstop
    ori   $t9, $zero, 254
.Ldone:
    lui   $t9, 0x4c41
    ori   $t9, $t9, 0x5431
.Lstop:
    sw    $zero, 8($t0)
    sw    $zero, 12($t0)
    sync
    jr    $ra
    sw    $t9, 0($v0)
probe_latch_end:
