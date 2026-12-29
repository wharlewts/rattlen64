/* SDK 5.2 rcp.h lines 310–361, 419, 451 and n64man/gdp/gDPPipeSync,
 * gDPFullSync. Test a matched zero versus CLR_DP_INTR write before SyncFull IRQ.
 * https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
 *
 * Complete 64-bit commands only. No rendering or texture operations.
 * Guarded KSEG1 scratch at physical 0x002e0000 through 0x002e0273,
 * plus the preceding guard and recovery at 0x002e4100..0x002e410b. No command writes RDRAM. Abort before
 * the next list on timeout. FLUSH stays clear.
 * https://n64brew.dev/wiki/MIPS_Interface
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_earlyack
    .globl probe_earlyack_end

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

    /* Preserve all sampled bits while fitting eight windows per trial.
     * Pack STATUS in bits 8..18 and MI.DP in bit 5, then raw CURRENT. */
    .macro compact off, intervene=0
    lw      $t6, 12($t0)
    lw      $t7, 8($t0)
    lw      $t8, 8($t1)
    .if \intervene
    /* One store immediately after the MI load, without a data-dependent
     * branch. Capture STATUS and MI.DP again before doing any packing. */
    sw      $v1, 0($t1)
    lw      $t9, 12($t0)
    lw      $v0, 8($t1)
    .endif
    andi    $t6, $t6, 0x777
    andi    $t8, $t8, 32
    sll     $t6, $t6, 8
    or      $t6, $t6, $t8
    .if \intervene
    andi    $t9, $t9, 0x777
    andi    $v0, $v0, 32
    sll     $t9, $t9, 19
    sll     $v0, $v0, 25
    or      $t6, $t6, $t9
    or      $t6, $t6, $v0
    .endif
    sw      $t6, \off($a1)
    sw      $t7, (\off+4)($a1)
    .endm

probe_earlyack:
    lui     $t0, 0xa410
    lui     $t1, 0xa430
    lui     $t2, 0xa02e
    lui     $t3, 0x002e
    ori     $t5, $zero, 0x0800
    lui     $t9, 0xa404
    poll    $t9, 16, 13, 1, 1     /* SP halted and no SP DMA */
    poll    $t0, 12, 0x772, 0, 2  /* no freeze, pending list or busy unit */
    ori     $t6, $zero, 0x11       /* clear XBUS and FLUSH */
    sw      $t6, 12($t0)

    addiu   $a1, $a0, 4
    ori     $a2, $zero, 4
earlyack_trial:
    /* MI_MODE writes in order: zero, CLR_DP_INTR, CLR_DP_INTR, zero. */
    addiu   $a3, $a2, -2
    sltiu   $a3, $a3, 2
    sll     $v1, $a3, 11
    ori     $a3, $zero, 0x10
    poll    $t0, 12, 0x777, 0, 3
    /* Rebuild at one base only after idle. For a2 = 4,3 use 69
     * PipeSync words. For a2 = 2,1 use 77. End with one SyncFull. */
    lui     $t6, 0xe700
    or      $t7, $t2, $zero
    sltiu   $t8, $a2, 3
    sll     $t8, $t8, 3
    addiu   $t8, $t8, 69
3:  sw      $t6, 0($t7)
    sw      $zero, 4($t7)
    addiu   $t8, $t8, -1
    bne     $t8, $zero, 3b
    addiu   $t7, $t7, 8
    lui     $t6, 0xe900
    sw      $t6, 0($t7)
    sw      $zero, 4($t7)
    ori     $t8, $zero, 0x2468
    sw      $t8, 8($t7)
    subu    $t4, $t7, $t2
    addu    $t4, $t4, $t3
    addiu   $t4, $t4, 8
    sw      $t6, 0x4100($t2)       /* separate recovery SyncFull */
    sw      $zero, 0x4104($t2)
    ori     $t6, $zero, 0x1357
    ori     $t8, $zero, 0x369c
    sw      $t6, -4($t2)
    sw      $t8, 0x4108($t2)
    sync

    /* Check both words of the terminal command and its trailing guard
     * before submitting. Keep the START store at the same I-cache line
     * offset as next_progress. ACK in either case, including failure. */
    lw      $t6, 0($t7)
    lw      $t8, 4($t7)
    lw      $t9, 8($t7)
    lui     $v0, 0xe900
    xor     $t6, $t6, $v0
    or      $t6, $t6, $t8
    xori    $t9, $t9, 0x2468
    or      $t6, $t6, $t9
    beq     $t6, $zero, 8f
    sw      $t5, 0($t1)
    stop    14
8:  poll    $t1, 8, 32, 0, 4
    sw      $t7, 0($a1)

    sw      $t3, 0($t0)
    sw      $t4, 4($t0)
    lw      $t9, 12($t0)
    sw      $a3, 12($t0)
    observe 8
    andi    $t9, $t9, 0x777
    sw      $t9, 4($a1)

    /* Cumulative iterations of the same three-instruction loop.
     * Use the common END with MI.DP low window at iteration 1280. */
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
    ori     $t6, $zero, 256
4:  addiu   $t6, $t6, -1
    bne     $t6, $zero, 4b
    nop
    compact 44, 1
    ori     $t6, $zero, 768
4:  addiu   $t6, $t6, -1
    bne     $t6, $zero, 4b
    nop
    compact 52
    ori     $t6, $zero, 1024
4:  addiu   $t6, $t6, -1
    bne     $t6, $zero, 4b
    nop
    compact 60
    lui     $t6, 2
    addiu   $t6, $t6, -3072
4:  addiu   $t6, $t6, -1
    bne     $t6, $zero, 4b
    nop
    compact 68
    ori     $t6, $zero, 0x10
    sw      $t6, 12($t0)
    poll    $t0, 12, 0x777, 0, 5
    compact 76
    sw      $t5, 0($t1)
    poll    $t1, 8, 32, 0, 6
    sw      $t7, 84($a1)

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
    sw      $t7, 88($a1)
    poll    $t0, 12, 0x777, 0, 10
    sw      $t7, 92($a1)
    lw      $t6, 8($t0)
    sw      $t5, 0($t1)
    sw      $t6, 96($a1)
    poll    $t1, 8, 32, 0, 11
    sw      $t7, 100($a1)

    lw      $t6, 96($a1)
    ori     $t7, $t3, 0x4108
    beq     $t6, $t7, 6f
    nop
    stop    12

6:  lui     $v0, 0xa000
    or      $v0, $v0, $t4
    lw      $t6, -4($t2)
    lw      $t7, 0($v0)
    lw      $t8, -8($v0)
    lw      $t9, 0x4100($t2)
    lw      $v1, 0x4108($t2)
    sw      $t6, 104($a1)
    sw      $t7, 108($a1)
    sw      $t8, 112($a1)
    sw      $t9, 116($a1)
    sw      $v1, 120($a1)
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
    bne     $a2, $zero, earlyack_trial
    addiu   $a1, $a1, 124

    sync
    lui     $v0, 0x4541
    ori     $v0, $v0, 0x4b31
    jr      $ra
    sw      $v0, 0($a0)
probe_earlyack_end:
