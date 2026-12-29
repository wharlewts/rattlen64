/* NEC VR4300 U10504EJ7V0UM00 §§6.3.5-7, 6.4.2, 6.4.18 and ERET.
 * Nintendo SDK 5.2, allman52/header/rcp.htm, MI_INTR_MASK_REG, PI_STATUS,
 * AI_STATUS, VI_CURRENT, VI_INTR, DPC_STATUS, MI_CLR_DP_INTR.
 * https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
 * All sources latched individually with MI masked. Exercise each delivery
 * gate with the very same event before letting the handler acknowledge it.
 * NTSC timing as in common/vi_screen.c. Interrupt latency UNPINNED. */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_irq
    .globl probe_irq_end

    .macro publish
    cache 0x19, 0x180($t1)
    sync
    cache 0x10, 0x180($t1)
    nop
    nop
    nop
    .endm

    .macro prepare index, src, command, base, off, ack
    addiu $a0, $v0, 12+96*\index
    ori   $a1, $zero, \src
    ori   $t6, $zero, \command
    lui   $a2, \base
    ori   $a2, $a2, \off
    ori   $a3, $zero, \ack
    sw    $a3, 0($a2)
    lw    $t1, 8($t0)
    and   $t1, $t1, $a1
    sw    $t1, 0($a0)
    .endm

    /* Stop on timeout, retain source as preflight error and restore
     * vector, VI state and masks. 524288 polls include at least one
     * NTSC frame in both current model modes. */
    .macro await_source
    lui   $t3, 8
1:  lw    $t1, 8($t0)
    and   $t1, $t1, $a1
    bne   $t1, $zero, 2f
    addiu $t3, $t3, -1
    bne   $t3, $zero, 1b
    nop
    b     .Lfail
    nop
2:  sw    $t1, 4($a0)
    .endm

    .macro vi index, line
    lui   $t2, 0xa440
    ori   $t1, $zero, 1023
    sw    $t1, 12($t2)              /* inhibit match before clearing */
    prepare \index, 8, 0x80, 0xa440, 16, 0
    ori   $t1, $zero, \line
    sw    $t1, 12($t2)
    await_source
    lw    $t1, 16($t2)
    andi  $t1, $t1, 0x3fe          /* field-independent CURRENT */
    jal   .Ldeliver
    sw    $t1, 8($a0)
    .endm

    .macro status bits
    lui   $t1, 0x3400
    ori   $t1, $t1, \bits
    mtc0  $t1, $12
    .endm

    /* Record (entry count << 16) | (Status & 0x407), then IP2. */
    .macro blocked bits, out
    status \bits
    .rept 64
    nop
    .endr
    mfc0  $t1, $12
    mfc0  $t2, $13
    lw    $t3, 48($a0)
    andi  $t1, $t1, 0x407
    sll   $t3, $t3, 16
    or    $t1, $t1, $t3
    sw    $t1, \out($a0)
    andi  $t2, $t2, 0x400
    sw    $t2, \out+4($a0)
    status 0
    nop
    nop
    nop
    nop
    .endm

probe_irq:
    addiu $sp, $sp, -16
    sw    $ra, 0($sp)
    or    $v0, $a0, $zero
    lui   $t0, 0xa430
    ori   $t1, $zero, 0x555
    sw    $t1, 12($t0)
    lui   $t1, 0x4952
    ori   $t1, $t1, 0x5131
    sw    $t1, 0($v0)
    lui   $t1, 0xa440
    lw    $t7, 12($t1)
    lw    $t8, 24($t1)
    lw    $t9, 28($t1)
    lw    $v1, 32($t1)
    lui   $t1, 0x8000
    lw    $t4, 0x180($t1)
    lw    $t5, 0x184($t1)
    la    $t2, .Ljump
    lw    $t3, 0($t2)
    sw    $t3, 0x180($t1)
    sw    $zero, 0x184($t1)
    publish

    /* PI. Do not start a second transfer while the bus is busy. */
    ori   $a1, $zero, 16
    lui   $t2, 0xa460
    ori   $t3, $zero, 4096
1:  lw    $t1, 16($t2)
    andi  $t1, $t1, 7
    beq   $t1, $zero, 2f
    addiu $t3, $t3, -1
    bne   $t3, $zero, 1b
    nop
    b     .Lfail
    nop
2:  prepare 0, 16, 0x200, 0xa460, 16, 2
    lui   $t1, 0xa027
    sw    $zero, 0($t1)
    sync
    lui   $t1, 0x0027
    sw    $t1, 0($t2)
    lui   $t1, 0x1001
    sw    $t1, 4($t2)
    ori   $t1, $zero, 15
    sw    $t1, 12($t2)
    await_source
    lw    $t1, 16($t2)
    andi  $t1, $t1, 7
    bne   $t1, $zero, .Lfail
    nop
    lui   $t1, 0xa027
    lw    $t1, 0($t1)
    jal   .Ldeliver
    sw    $t1, 8($a0)

    /* DP. One SyncFull in uncached RDRAM. */
    prepare 1, 32, 0x800, 0xa430, 0, 0x800
    lui   $t2, 0xa025
    lui   $t1, 0xe900
    sw    $t1, 0($t2)
    sw    $zero, 4($t2)
    sync
    lui   $t2, 0xa410
    ori   $t1, $zero, 0x15
    sw    $t1, 12($t2)
    lui   $t1, 0x0025
    sw    $t1, 0($t2)
    addiu $t1, $t1, 8
    sw    $t1, 4($t2)
    await_source
    lw    $t1, 8($t2)
    jal   .Ldeliver
    sw    $t1, 8($a0)

    /* AI. Submit two silence buffers. Discard the initial edge and
     * wait until the queue drains before admitting its latched IRQ. */
    lui   $t2, 0xa450
    sw    $zero, 8($t2)
    prepare 2, 4, 0x20, 0xa450, 12, 0
    lw    $t1, 12($t2)
    srl   $t1, $t1, 30
    bne   $t1, $zero, .Lfail
    nop
    lui   $t1, 0xa02a
    ori   $t3, $zero, 128
1:  sw    $zero, 0($t1)
    addiu $t3, $t3, -1
    bne   $t3, $zero, 1b
    addiu $t1, $t1, 4
    sync
    ori   $t1, $zero, 1519
    sw    $t1, 16($t2)
    ori   $t1, $zero, 15
    sw    $t1, 20($t2)
    ori   $t1, $zero, 1
    sw    $t1, 8($t2)
    lui   $t1, 0x002a
    ori   $t3, $zero, 256
    sw    $t1, 0($t2)
    sw    $t3, 4($t2)
    addiu $t1, $t1, 256
    sw    $t1, 0($t2)
    sw    $t3, 4($t2)
    sw    $zero, 12($t2)
    lui   $t3, 2
1:  lw    $t1, 12($t2)
    srl   $t1, $t1, 30
    beq   $t1, $zero, 2f
    addiu $t3, $t3, -1
    bne   $t3, $zero, 1b
    nop
    b     .Lfail
    nop
2:  sw    $t1, 8($a0)
    await_source
    jal   .Ldeliver
    sw    $zero, 8($t2)

    /* VI. Both variants program the same NTSC periods. Leave the
     * framebuffer, pixel format and scale unchanged. */
    lui   $t2, 0xa440
    lui   $t1, 0x0c15
    ori   $t1, $t1, 0x0c15
    sw    $t1, 32($t2)
    ori   $t1, $zero, 0x0c15
    sw    $t1, 28($t2)
    ori   $t1, $zero, 525
    sw    $t1, 24($t2)
    vi 3, 64
    vi 4, 320
    b     .Lrestore
    nop

.Lfail:
    sw    $a1, 0($v0)
    lui   $t1, 0xa450
    sw    $zero, 8($t1)
    ori   $t1, $zero, 16
    bne   $a1, $t1, .Lrestore
    nop
    lui   $t1, 0xa460
    ori   $t2, $zero, 3
    sw    $t2, 16($t1)
.Lrestore:
    lui   $t1, 0xa440
    sw    $v1, 32($t1)
    sw    $t9, 28($t1)
    sw    $t8, 24($t1)
    sw    $t7, 12($t1)
    sw    $zero, 16($t1)
    lui   $t1, 0x8000
    sw    $t4, 0x180($t1)
    sw    $t5, 0x184($t1)
    publish
    lui   $t1, 0xa000
    lw    $t2, 0x180($t1)
    xor   $t4, $t4, $t2
    lw    $t2, 0x184($t1)
    xor   $t5, $t5, $t2
    or    $t4, $t4, $t5
    sw    $t4, 4($v0)
    mfc0  $t1, $12
    lw    $ra, 0($sp)
    sw    $t1, 8($v0)
    jr    $ra
    addiu $sp, $sp, 16

.Ldeliver:
    lw    $t1, 12($t0)
    sw    $t1, 12($a0)
    blocked 0x401, 16             /* MI mask */
    sw    $t6, 12($t0)
    blocked 0x001, 24             /* IM2 */
    blocked 0x400, 32             /* IE */
    lw    $t1, 8($t0)
    and   $t1, $t1, $a1
    sw    $t1, 40($a0)
    lw    $t1, 12($t0)
    sw    $t1, 44($a0)
    la    $t2, .Lfirst
    la    $t3, .Llast
    status 0x401
.Lfirst:
    .rept 128
    nop
    .endr
.Llast:
    nop
.Lrecover:
    mfc0  $t1, $12
    nop
    andi  $t1, $t1, 0x407
    sw    $t1, 72($a0)
    status 0
    nop
    nop
    nop
    nop
    lw    $t1, 8($t0)
    and   $t1, $t1, $a1
    sw    $t1, 76($a0)
    mfc0  $t1, $13
    nop
    andi  $t1, $t1, 0x400
    sw    $t1, 80($a0)
    lw    $t1, 12($t0)
    sw    $t1, 84($a0)
    ori   $t1, $zero, 0x555
    sw    $t1, 12($t0)
    sw    $a3, 0($a2)
    lw    $t1, 12($t0)
    sw    $t1, 88($a0)
    mfc0  $t1, $12
    nop
    jr    $ra
    sw    $t1, 92($a0)

.Ljump:
    j     .Lhandler
    nop
.Lhandler:
    lw    $k0, 48($a0)
    addiu $k0, $k0, 1
    sw    $k0, 48($a0)
    addiu $k0, $k0, -1
    bne   $k0, $zero, .Labort
    nop
    mfc0  $k1, $13
    lui   $k0, 0x8000
    ori   $k0, $k0, 0x47c
    and   $k1, $k1, $k0
    sw    $k1, 52($a0)
    andi  $k1, $k1, 0x7c
    bne   $k1, $zero, .Labort
    nop
    mfc0  $k0, $12
    nop
    andi  $k0, $k0, 0x407
    sw    $k0, 56($a0)
    mfc0  $k0, $14
    nop
    sltu  $k1, $k0, $t2
    sltu  $k0, $t3, $k0
    or    $k1, $k1, $k0
    xori  $k1, $k1, 1
    sw    $k1, 60($a0)
    lw    $k0, 8($t0)
    and   $k0, $k0, $a1
    sw    $k0, 64($a0)
    lw    $k0, 12($t0)
    sw    $k0, 68($a0)
    sw    $a3, 0($a2)
    lw    $k0, 8($t0)
    .rept 16
    nop
    .endr
    eret
    nop
.Labort:
    /* Preserve first entry, prevent an interrupt storm and skip to
     * cleanup after any unexpected second entry or synchronous fault. */
    lui   $k0, 0x3400
    ori   $k0, $k0, 2
    mtc0  $k0, $12
    nop
    nop
    la    $k0, .Lrecover
    mtc0  $k0, $14
    nop
    nop
    nop
    nop
    eret
    nop
probe_irq_end:
