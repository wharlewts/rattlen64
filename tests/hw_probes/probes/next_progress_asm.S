/* SDK 5.2 rcp.h lines 310–361, 419, 451 and n64man/gdp/gDPPipeSync,
 * gDPFullSync. The effect of asserting FLUSH during a list is a hypothesis.
 * https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
 *
 * Complete 64-bit commands only. No rendering or texture operations.
 * Guarded KSEG1 scratch at physical 0x002e0000 through 0x002e410b,
 * plus the preceding guard. No command writes RDRAM. Abort before
 * the next list on timeout. No poll or exit with our FLUSH asserted.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_progress
    .globl probe_progress_end

    .macro stop stage
    ori     $v0, $zero, \stage
    jr      $ra
    sw      $v0, 0($a0)
    .endm

    /* t7 receives the masked result. */
    .macro poll reg, offset, mask, want, stage
    ori     $t6, $zero, 0x4000
1:  lw      $t7, \offset(\reg)
    nop
    andi    $t7, $t7, \mask
    xori    $t8, $t7, \want
    beq     $t8, $zero, 2f
    addiu   $t6, $t6, -1
    bne     $t6, $zero, 1b
    nop
    stop    \stage
2:
    .endm

    /* Each snapshot uses three sequential reads. Keep raw CURRENT. */
    .macro observe off
    lw      $t6, 12($t0)
    lw      $t7, 8($t0)
    lw      $t8, 8($t1)
    andi    $t6, $t6, 0x777
    andi    $t8, $t8, 32
    sw      $t6, \off($a1)
    sw      $t7, (\off+4)($a1)
    sw      $t8, (\off+8)($a1)
    .endm

probe_progress:
    lui     $t0, 0xa410
    lui     $t1, 0xa430
    lui     $t2, 0xa02e
    lui     $t3, 0x002e
    ori     $t4, $t3, 0x4000
    ori     $t5, $zero, 0x0800
    lui     $t9, 0xa404
    poll    $t9, 16, 13, 1, 1     /* SP halted and no SP DMA */
    poll    $t0, 12, 0x772, 0, 2  /* no freeze, pending list or busy unit */
    ori     $t6, $zero, 0x11       /* clear XBUS and FLUSH */
    sw      $t6, 12($t0)

    /* 2,047 PipeSync commands followed by SyncFull. */
    lui     $t6, 0xe700
    or      $t7, $t2, $zero
    ori     $t8, $zero, 2047
3:  sw      $t6, 0($t7)
    sw      $zero, 4($t7)
    addiu   $t8, $t8, -1
    bne     $t8, $zero, 3b
    addiu   $t7, $t7, 8
    lui     $t6, 0xe900
    sw      $t6, 0x3ff8($t2)
    sw      $zero, 0x3ffc($t2)
    sw      $t6, 0x4100($t2)       /* separate recovery SyncFull */
    sw      $zero, 0x4104($t2)
    ori     $t6, $zero, 0x1357
    ori     $t7, $zero, 0x2468
    ori     $t8, $zero, 0x369c
    sw      $t6, -4($t2)
    sw      $t7, 0x4000($t2)
    sw      $t8, 0x4108($t2)
    sync

    addiu   $a1, $a0, 4
    ori     $a2, $zero, 4
progress_trial:
    /* With a2 counting down, only 3 and 2 select SET_FLUSH. */
    addiu   $a3, $a2, -2
    sltiu   $a3, $a3, 2
    addiu   $a3, $a3, 1
    sll     $a3, $a3, 4
    poll    $t0, 12, 0x777, 0, 3
    sw      $t5, 0($t1)
    poll    $t1, 8, 32, 0, 4
    sw      $t7, 0($a1)

    sw      $t3, 0($t0)
    sw      $t4, 4($t0)
    lw      $t9, 12($t0)
    sw      $a3, 12($t0)
    observe 8
    andi    $t9, $t9, 0x777
    sw      $t9, 4($a1)

    /* Cumulative iterations of the same three-instruction loop.
     * Only fixed delays and readback until the unconditional release. */
    ori     $t6, $zero, 64
4:  addiu   $t6, $t6, -1
    bne     $t6, $zero, 4b
    nop
    observe 20
    ori     $t6, $zero, 960
4:  addiu   $t6, $t6, -1
    bne     $t6, $zero, 4b
    nop
    observe 32
    lui     $t6, 2
    addiu   $t6, $t6, -1024
4:  addiu   $t6, $t6, -1
    bne     $t6, $zero, 4b
    nop
    observe 44
    ori     $t6, $zero, 0x10
    sw      $t6, 12($t0)
    observe 56
    poll    $t0, 12, 0x777, 0, 5
    observe 68
    sw      $t5, 0($t1)
    poll    $t1, 8, 32, 0, 6
    sw      $t7, 80($a1)

    /* Do not submit a recovery command behind an unfinished list. */
    lw      $t6, 8($t0)
    nop
    beq     $t6, $t4, 5f
    nop
    stop    7
5:  poll    $t0, 12, 0x777, 0, 8
    ori     $t6, $t3, 0x4100
    ori     $t7, $t3, 0x4108
    sw      $t6, 0($t0)
    sw      $t7, 4($t0)
    poll    $t1, 8, 32, 32, 9
    sw      $t7, 84($a1)
    poll    $t0, 12, 0x777, 0, 10
    sw      $t7, 88($a1)
    lw      $t6, 8($t0)
    sw      $t5, 0($t1)
    sw      $t6, 92($a1)
    poll    $t1, 8, 32, 0, 11
    sw      $t7, 96($a1)

    lw      $t6, 92($a1)
    ori     $t7, $t3, 0x4108
    beq     $t6, $t7, 6f
    nop
    stop    12

6:  lw      $t6, -4($t2)
    lw      $t7, 0x4000($t2)
    lw      $t8, 0x3ff8($t2)
    lw      $t9, 0x4100($t2)
    lw      $v1, 0x4108($t2)
    sw      $t6, 100($a1)
    sw      $t7, 104($a1)
    sw      $t8, 108($a1)
    sw      $t9, 112($a1)
    sw      $v1, 116($a1)
    xori    $t6, $t6, 0x1357
    xori    $t7, $t7, 0x2468
    xori    $v1, $v1, 0x369c
    or      $t6, $t6, $t7
    or      $t6, $t6, $v1
    lui     $t7, 0xe900
    xor     $t8, $t8, $t7
    xor     $t9, $t9, $t7
    or      $t6, $t6, $t8
    or      $t6, $t6, $t9
    beq     $t6, $zero, 7f
    nop
    stop    13
7:  addiu   $a2, $a2, -1
    bne     $a2, $zero, progress_trial
    addiu   $a1, $a1, 120

    sync
    lui     $v0, 0x5052
    ori     $v0, $v0, 0x4731
    jr      $ra
    sw      $v0, 0($a0)
probe_progress_end:
