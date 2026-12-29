/* Platform probe, I_boot. No timing assertions. All target bytes are
 * uncached, physical 0x00250000..0x0025009f outside image, VI and stack.
 * https://n64brew.dev/wiki/Reality_Signal_Processor/Interface
 * https://n64brew.dev/wiki/MIPS_Interface
 * https://n64brew.dev/wiki/Reality_Display_Processor
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_sp
    .globl probe_sp_end

    /* Each poll takes at most 4096 samples. Timeout returns a distinct
     * failing preflight word instead of proceeding with incomplete data. */
    .macro poll base, off, mask, ready, code
    ori   $v0, $zero, 4096
1:  lw    $v1, \off(\base)
    andi  $v1, $v1, \mask
    \ready $v1, $zero, 2f
    addiu $v0, $v0, -1
    bne   $v0, $zero, 1b
    nop
    ori   $v1, $zero, \code
    jr    $ra
    sw    $v1, 0($a0)
2:
    .endm

    .macro sample base, offset, row
    lw    $t8, \offset(\base)
    sw    $t8, (4 * \row)($a0)
    .endm

    .macro masked base, offset, bits, row
    lw    $t8, \offset(\base)
    andi  $t8, $t8, \bits
    sw    $t8, (4 * \row)($a0)
    .endm

    .macro ip2 row
    nop
    nop
    mfc0  $t8, $13
    nop
    andi  $t8, $t8, 0x400
    sw    $t8, (4 * \row)($a0)
    .endm

probe_sp:
    lui   $t0, 0xa404               /* SP registers */
    lui   $t1, 0xa400               /* DMEM */
    lui   $t2, 0xa025               /* RDRAM KSEG1 */
    lui   $t3, 0x0025               /* RDRAM physical */
    lui   $t4, 0xa430               /* MI */
    lui   $t5, 0xa408               /* SP PC */
    lui   $t6, 0xa410               /* DPC */
    lui   $t7, 0x5350
    ori   $t7, $t7, 0x3031
    sw    $t7, 0($a0)
    ori   $t7, $zero, 0x555         /* Mask all six MI sources */
    sw    $t7, 12($t4)
    ori   $t7, $zero, 0xae          /* Halt, clear broke, IRQ, step and IB */
    sw    $t7, 16($t0)
    poll  $t0, 24, 1, beq, 1

    /* 1030. Read sets the semaphore, any write clears it. */
    sw    $zero, 28($t0)
    sample $t0, 28, 1
    sample $t0, 28, 2
    sw    $zero, 28($t0)
    sample $t0, 28, 3
    sw    $zero, 28($t0)

    /* 1031. Two eight-byte rows and eight bytes of skipped RDRAM. */
    ori   $t7, $zero, 0x1357
    sw    $t7, 0($t2)
    ori   $t7, $zero, 0x2468
    sw    $t7, 4($t2)
    ori   $t7, $zero, 0x7777
    sw    $t7, 8($t2)
    sw    $t7, 12($t2)
    ori   $t7, $zero, 0x369a
    sw    $t7, 16($t2)
    ori   $t7, $zero, 0x48bc
    sw    $t7, 20($t2)
    ori   $t7, $zero, 0x100
    sw    $t7, 0($t0)
    sw    $t3, 4($t0)
    lui   $t9, 0x0080
    ori   $t9, $t9, 0x1007
    sw    $t9, 8($t0)
    poll  $t0, 24, 1, beq, 2
    sample $t1, 0x100, 4
    sample $t1, 0x104, 5
    sample $t1, 0x108, 6
    sample $t1, 0x10c, 7
    masked $t4, 8, 1, 8

    /* 1032. Reverse direction. Check both guards and the skipped gap. */
    ori   $t7, $zero, 0x7777
    sw    $t7, 60($t2)
    sw    $t7, 64($t2)
    sw    $t7, 68($t2)
    sw    $t7, 72($t2)
    sw    $t7, 76($t2)
    sw    $t7, 80($t2)
    sw    $t7, 84($t2)
    sw    $t7, 88($t2)
    ori   $t7, $zero, 0x100
    sw    $t7, 0($t0)
    ori   $t7, $t3, 64
    sw    $t7, 4($t0)
    sw    $t9, 12($t0)
    poll  $t0, 24, 1, beq, 3
    sample $t2, 60, 9
    sample $t2, 64, 10
    sample $t2, 68, 11
    sample $t2, 72, 12
    sample $t2, 76, 13
    sample $t2, 80, 14
    sample $t2, 84, 15
    sample $t2, 88, 16
    masked $t4, 8, 1, 17

    /* 1033. DMA this hand-encoded scalar program to IMEM and run it. */
    lui   $t7, 0x8c01
    ori   $t7, $t7, 0x100           /* lw r1, 0x100(zero) */
    sw    $t7, 96($t2)
    sw    $zero, 100($t2)           /* nop */
    lui   $t7, 0x2421
    ori   $t7, $t7, 7               /* addiu r1, r1, 7 */
    sw    $t7, 104($t2)
    lui   $t7, 0xac01
    ori   $t7, $t7, 0x110           /* sw r1, 0x110(zero) */
    sw    $t7, 108($t2)
    ori   $t7, $zero, 13            /* break */
    sw    $t7, 112($t2)
    sw    $zero, 116($t2)           /* nop */
    ori   $t7, $zero, 0x1000
    sw    $t7, 0($t0)
    ori   $t7, $t3, 96
    sw    $t7, 4($t0)
    ori   $t7, $zero, 23
    sw    $t7, 8($t0)
    poll  $t0, 24, 1, beq, 4
    sw    $zero, 0x110($t1)
    sw    $zero, 0($t5)
    ori   $t7, $zero, 5
    sw    $t7, 16($t0)
    poll  $t0, 16, 1, bne, 5
    sample $t1, 0x110, 18
    masked $t0, 16, 0x43, 19
    masked $t4, 8, 1, 20

    /* 1034. Rewind PC, change the operand and enable interrupt on BREAK. */
    ori   $t7, $zero, 0x2469
    sw    $t7, 0x100($t1)
    sw    $zero, 0($t5)
    ori   $t7, $zero, 0x105
    sw    $t7, 16($t0)
    poll  $t0, 16, 1, bne, 6
    sample $t1, 0x110, 21
    masked $t0, 16, 0x43, 22
    masked $t4, 8, 1, 23

    /* 1035. Masked and unmasked MI SP interrupt at Cause.IP2. */
    ip2 24
    ori   $t7, $zero, 2
    sw    $t7, 12($t4)
    sample $t4, 12, 25
    ip2 26

    /* 1036. Acknowledge SP and clear BROKE and IB, preserving HALT. */
    ori   $t7, $zero, 0x8c
    sw    $t7, 16($t0)
    masked $t4, 8, 1, 27
    ip2 28
    masked $t0, 16, 0x43, 29

    /* 1037. Software SP interrupt remains pending when masked. */
    ori   $t7, $zero, 16
    sw    $t7, 16($t0)
    masked $t4, 8, 1, 30
    ip2 31
    ori   $t7, $zero, 1
    sw    $t7, 12($t4)
    ip2 32
    masked $t4, 8, 1, 33

    /* 1038. Unmask DP alone. One RDRAM SyncFull command raises its IRQ. */
    ori   $t7, $zero, 0x800
    sw    $t7, 0($t4)
    sw    $t7, 12($t4)
    lui   $t7, 0xe900
    sw    $t7, 128($t2)
    sw    $zero, 132($t2)
    ori   $t7, $zero, 0x15          /* Clear XBUS, FREEZE, FLUSH */
    sw    $t7, 12($t6)
    ori   $t7, $t3, 128
    sw    $t7, 0($t6)
    ori   $t7, $t3, 136
    sw    $t7, 4($t6)
    poll  $t4, 8, 32, bne, 7
    sample $t6, 8, 34
    masked $t4, 8, 0x21, 35
    sample $t4, 12, 36
    ip2 37

    /* 1039. DP acknowledgement must not discard the masked SP source. */
    ori   $t7, $zero, 0x800
    sw    $t7, 0($t4)
    masked $t4, 8, 0x21, 38
    ip2 39
    ori   $t7, $zero, 8
    sw    $t7, 16($t0)
    masked $t4, 8, 0x21, 40
    ori   $t7, $zero, 0x400
    sw    $t7, 12($t4)
    sample $t4, 12, 41
    jr    $ra
    nop
probe_sp_end:
