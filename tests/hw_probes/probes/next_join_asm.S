/* Cold 8 MiB emulator probes. Scratch lines at physical 0x00268000
 * and 0x00668000, index 0, with a same-index conflict at +8192.
 * MMIO and KSEG1 accesses bypass the CPU D-cache. No timing assertions.
 * https://n64brew.dev/wiki/VR4300
 * https://n64brew.dev/wiki/Reality_Signal_Processor/Interface
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_join
    .globl probe_join_end

    /* Every poll is bounded. Return a failing preflight on timeout. */
    .macro idle
    ori   $v0, $zero, 4096
1:  lw    $v1, 24($t3)
    beq   $v1, $zero, 2f
    addiu $v0, $v0, -1
    bne   $v0, $zero, 1b
    nop
    jr    $ra
    sw    $zero, 0($a1)
2:
    .endm

    /* Last word of each case records the linked trigger instruction PC. */
    .macro point
    lui   $v0, %hi(3f)
    addiu $v0, $v0, %lo(3f)
    sw    $v0, 20($a0)
3:
    .endm

    .macro sample i, base, off=0
    lw    $v0, \off(\base)
    sw    $v0, (4 * \i)($a0)
    .endm

    .macro seed
    addiu $a0, $a0, 24
    cache 0x01, 0($t0)
    cache 0x01, 16($t0)
    sw    $t5, 0($t1)
    sw    $t9, 4($t1)
    sw    $t5, 8($t1)
    sw    $t9, 12($t1)
    sw    $t9, 16($t1)
    sw    $t9, 8192($t1)
    .endm

    /* Write 8 or 16 bytes from DMEM 0x100 to RDRAM. */
    .macro push off, len
    ori   $v0, $zero, 0x100
    sw    $v0, 0($t3)
    addiu $v0, $t2, \off
    sw    $v0, 4($t3)
    ori   $v1, $zero, \len
    point
    sw    $v1, 12($t3)
    idle
    .endm

    /* Read one doubleword into a separate DMEM destination. */
    .macro pull
    ori   $v0, $zero, 0x120
    sw    $v0, 0($t3)
    sw    $t2, 4($t3)
    ori   $v0, $zero, 7
    sw    $v0, 8($t3)
    idle
    .endm

    .macro cases hi, other, upper, lower
    lui   $t2, \hi
    ori   $t2, $t2, 0x8000
    lui   $t0, 0x8000
    or    $t0, $t0, $t2
    lui   $t1, 0xa000
    or    $t1, $t1, $t2
    lui   $a2, \other
    ori   $a2, $a2, 0x8000
    lui   $t5, \upper
    ori   $t5, $t5, \lower

    /* 1060/70. SP reads backing memory before and after HitWriteback. */
    seed
    sw    $t6, 0($t0)
    sample 0, $t0
    sample 1, $t1
    pull
    sample 2, $t4, 0x120
    point
    cache 0x19, 0($t0)
    sample 3, $t1
    pull
    sample 4, $t4, 0x120

    /* 1061/71. A clean hit is stale until invalidation. */
    seed
    sample 0, $t0
    push 0, 15
    sample 1, $t0
    sample 2, $t1
    cache 0x11, 0($t0)
    sample 3, $t0
    sample 4, $t0, 12

    /* 1062/72. Conflict eviction replaces the DMA bytes with a dirty line. */
    seed
    sw    $t6, 0($t0)
    push 0, 15
    sample 0, $t0
    sample 1, $t1
    sample 2, $t0, 8192
    sample 3, $t1
    sample 4, $t1, 12

    /* 1063/73. An eight-byte DMA into the untouched half is lost on WB. */
    seed
    sw    $t6, 0($t0)
    push 8, 7
    sample 0, $t0, 8
    sample 1, $t1, 8
    sample 2, $t1, 12
    cache 0x19, 0($t0)
    sample 3, $t1, 8
    sample 4, $t1

    /* 1064/74. Dropping the dirty line preserves both DMA words. */
    seed
    sw    $t6, 0($t0)
    push 0, 7
    sample 0, $t0
    sample 1, $t1
    cache 0x11, 0($t0)
    sample 2, $t0
    sample 3, $t1
    sample 4, $t0, 4

    /* 1065/75. Hit operations miss the other tag. Index WB invalidates. */
    seed
    sw    $t6, 0($t0)
    cache 0x15, 8192($t0)
    sample 0, $t1
    cache 0x11, 8192($t0)
    sample 1, $t0
    sample 2, $t1
    point
    cache 0x01, 8192($t0)
    sample 3, $t1
    sw    $t7, 0($t1)
    sample 4, $t0

    /* 1066/76. Big-endian partial stores and HitWritebackInvalidate. */
    seed
    sb    $t6, 0($t0)
    sh    $t6, 6($t0)
    swl   $t6, 10($t0)
    swr   $t6, 13($t0)
    sample 0, $t1
    point
    cache 0x15, 0($t0)
    sample 1, $t1
    sample 2, $t1, 4
    sample 3, $t1, 8
    sample 4, $t1, 12

    /* 1067/77. Invalidate before DMA. Guard both ends of the transfer. */
    seed
    sw    $t9, -4($t1)
    lw    $zero, 0($t0)
    cache 0x11, 0($t0)
    push 0, 7
    sample 0, $t1, -4
    sample 1, $t0
    sample 2, $t0, 4
    sample 3, $t0, 8
    sample 4, $t1, 12

    /* 1068/78. Unlike the shared-line case, adjacent DMA survives WB. */
    seed
    lw    $zero, 16($t0)
    sw    $t6, 0($t0)
    push 16, 7
    sample 0, $t0, 16
    sample 1, $t1, 16
    cache 0x15, 0($t0)
    sample 2, $t1
    sample 3, $t1, 16
    cache 0x11, 16($t0)
    sample 4, $t0, 20

    /* 1069/79. A written-back, clean line cannot clobber later DMA.
     * A different value at the other 4 MiB offset detects aliasing. */
    seed
    sw    $t8, 0($a2)
    sw    $t6, 0($t0)
    cache 0x19, 0($t0)
    sample 0, $t1
    push 0, 15
    sample 1, $t0
    sample 2, $t0, 8192
    sample 3, $t1
    sample 4, $a2
    .endm

probe_join:
    or    $a1, $a0, $zero
    lui   $v0, 0x4a4f
    ori   $v0, $v0, 0x494e
    sw    $v0, 0($a0)
    addiu $a0, $a0, -20             /* first seed advances to row 1 */
    lui   $t3, 0xa404
    lui   $t4, 0xa400
    ori   $v0, $zero, 2
    sw    $v0, 16($t3)
    idle
    lui   $t6, 0x89ab
    ori   $t6, $t6, 0xcdef
    lui   $t7, 0x5566
    ori   $t7, $t7, 0x7788
    lui   $t8, 0x99aa
    ori   $t8, $t8, 0xbbcc
    ori   $t9, $zero, 0x7777
    sw    $t7, 0x100($t4)
    sw    $t8, 0x104($t4)
    sw    $t6, 0x108($t4)
    sw    $t7, 0x10c($t4)
    cases 0x0026, 0xa066, 0x1357, 0x9bdf
    cases 0x0066, 0xa026, 0x2468, 0xace0
    jr    $ra
    nop
probe_join_end:
