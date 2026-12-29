/* Standalone single-use SI WR64B study. No PIF reads.
 * https://ultra64.ca/files/documentation/online-manuals/man-v5-2/allman52/header/rcp.htm
 * https://n64brew.dev/wiki/Joybus_Protocol
 * All timing assumptions UNPINNED. See busy.md before use.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_busy
    .globl probe_busy_end

    .macro pi_ready
    ori   $t6, $zero, 16384
1:  lw    $t7, 16($t0)
    nop
    andi  $t8, $t7, 4
    bne   $t8, $zero, .Lrefuse
    andi  $t8, $t7, 3
    beq   $t8, $zero, 2f
    addiu $t6, $t6, -1
    bne   $t6, $zero, 1b
    nop
    b     .Lrefuse
    nop
2:
    .endm

    .macro require off, expected
    pi_ready
    lw    $t7, \off($t1)
    nop
    bne   $t7, \expected, .Lrefuse
    nop
    .endm

    .macro spent
    require 64, $t2
    require 0, $zero
    require 4, $zero
    require 8, $zero
    require 12, $zero
    require 68, $t3
    .endm

probe_busy:
    ori   $t0, $zero, 1
    bne   $a1, $t0, .Lrefuse
    lui   $t0, 0x0080
    bne   $a2, $t0, .Lrefuse
    nop
    lw    $t2, 0($a3)
    lw    $t3, 4($a3)
    beq   $t2, $zero, .Lrefuse
    lui   $t0, 0xa460
    beq   $t3, $zero, .Lrefuse
    lui   $t1, 0xb3f0
    ori   $t1, $t1, 0x0f80
    lui   $t4, 0x4255
    ori   $t4, $t4, 0x5331
    lui   $t5, 0xbdaa
    ori   $t5, $t5, 0xacce
    require 0, $t4
    require 4, $t2
    require 8, $t3
    require 12, $t5
    require 64, $t2
    require 68, $t3

    /* Consume magic first. Discard one latch read before verification. */
    .irp slot,0,4,8,12
    pi_ready
    sw    $zero, \slot($t1)
    sync
    .endr
    pi_ready
    lw    $t7, 64($t1)
    nop
    spent
    spent
    pi_ready
    b     .Larmed
    nop
.Lrefuse:
    jr    $ra
    or    $v0, $zero, $zero

    /* Error exits skip all further requests and enter a separate drain. */
    .macro reject reg, stage
    bne   \reg, $zero, .Lcleanup
    ori   $v0, $zero, \stage
    .endm

    .macro idle fail
    ori   $t6, $zero, 16384
1:  lw    $t7, 24($t0)
    nop
    andi  $t8, $t7, 3
    beq   $t8, $zero, 2f
    addiu $t6, $t6, -1
    bne   $t6, $zero, 1b
    nop
    b     .Lcleanup
    ori   $v0, $zero, \fail
2:
    .endm

    /* Accept only BUSY* followed by COMPLETE. Once complete, proceed
     * straight to the mandatory complete + MI snapshot. */
    .macro control_wait
    xori  $t6, $t7, 1
    beq   $t6, $zero, 5f
    xori  $t6, $t7, 0x1000
    reject $t6, 13
5:  xori  $t6, $t8, 0x1000
    beq   $t6, $zero, 7f
    xori  $t6, $t8, 1
    reject $t6, 13
    xori  $t6, $t7, 1
    reject $t6, 13
    ori   $t9, $zero, 16384
6:  lw    $t7, 24($t0)
    nop
    andi  $t7, $t7, 0x100b
    xori  $t6, $t7, 0x1000
    beq   $t6, $zero, 7f
    xori  $t6, $t7, 1
    reject $t6, 13
    addiu $t9, $t9, -1
    bne   $t9, $zero, 6b
    nop
    b     .Lcleanup
    ori   $v0, $zero, 14
7:
    .endm

    .macro snapshot off
    lw    $t7, 24($t0)
    lw    $t8, 8($t1)
    andi  $t7, $t7, 0x100b
    andi  $t8, $t8, 2
    sw    $t7, \off($a0)
    sw    $t8, (\off+4)($a0)
    .endm


    /* Guard the 64-byte source and a second, identical safety pad.
     * Each has a terminator in byte 0 and zero control byte 63. */
    .macro check_source
    or    $a1, $t3, $zero
    ori   $a2, $zero, 16
    lui   $a3, 0xfe00
4:  lw    $t6, 0($a1)
    lw    $t7, 64($a1)
    xor   $t6, $t6, $a3
    xor   $t7, $t7, $a3
    or    $t6, $t6, $t7
    or    $t9, $t9, $t6
    or    $a3, $zero, $zero
    addiu $a2, $a2, -1
    bne   $a2, $zero, 4b
    addiu $a1, $a1, 4
    .endm

    .macro trial base, stage, overlap
    lw    $t6, -4($t3)
    lw    $t7, 128($t3)
    xori  $t6, $t6, 0x1357
    xori  $t7, $t7, 0x2468
    or    $t9, $t6, $t7
    check_source
    reject $t9, \stage
    lw    $t7, 24($t0)
    lw    $t8, 8($t1)
    andi  $t7, $t7, 0x100b
    andi  $t8, $t8, 2
    or    $t6, $t7, $t8
    reject $t6, (\stage+1)
    sw    $t2, 0($t0)
    lw    $t6, 0($t0)
    sw    $t6, \base($a0)
    xor   $t6, $t6, $t2
    reject $t6, (\stage+2)
    or    $t5, $zero, $zero
    sw    $t4, 16($t0)
    lw    $t7, 24($t0)
    nop
    andi  $t7, $t7, 0x100b
    .if \overlap
    /* Exactly one extra write to the same source and destination.
     * Issue only on pure DMA_BUSY. Immediate completion skips this. */
    xori  $t8, $t7, 1
    bne   $t8, $zero, 3f
    nop
    sw    $t4, 16($t0)
    ori   $t5, $zero, 1
3:
    .endif
    lw    $t8, 24($t0)
    sw    $t7, (\base+4)($a0)
    sw    $t5, (\base+8)($a0)
    andi  $t8, $t8, 0x100b
    sw    $t8, (\base+12)($a0)
    .if \overlap
    idle (\stage+4)
    .else
    control_wait
    .endif
    snapshot (\base+16)
    .if \overlap
    andi  $t7, $t7, 0x1003
    .endif
    xori  $t7, $t7, 0x1000
    xori  $t8, $t8, 2
    or    $t6, $t7, $t8
    reject $t6, (\stage+5)
    lw    $t6, -4($t3)
    lw    $t7, 128($t3)
    sw    $t6, (\base+24)($a0)
    sw    $t7, (\base+28)($a0)
    xori  $t6, $t6, 0x1357
    xori  $t7, $t7, 0x2468
    or    $t6, $t6, $t7
    reject $t6, (\stage+6)
    or    $t9, $zero, $zero
    check_source
    sltu  $t9, $zero, $t9
    sw    $t9, (\base+32)($a0)
    reject $t9, (\stage+7)
    lw    $t6, 0($t0)
    sw    $t6, (\base+36)($a0)
    xor   $t6, $t6, $t2
    reject $t6, (\stage+8)
    sw    $zero, 24($t0)
    sync
    snapshot (\base+40)
    .if \overlap
    andi  $t7, $t7, 0x1003
    .endif
    or    $t6, $t7, $t8
    reject $t6, (\stage+9)
    .endm

.Larmed:
    lui   $t0, 0xa480
    lui   $t1, 0xa430
    lui   $t4, 0x1fc0
    ori   $t4, $t4, 0x07c0
    snapshot 4
    or    $t6, $t7, $t8
    reject $t6, 1
    sw    $zero, 24($t0)
    sync
    snapshot 12
    or    $t6, $t7, $t8
    reject $t6, 3
    lui   $t2, 0x002b
    ori   $t2, $t2, 0x0100
    lui   $t3, 0xa000
    or    $t3, $t3, $t2
    ori   $t6, $zero, 0x1357
    ori   $t7, $zero, 0x2468
    sw    $t6, -4($t3)
    sw    $t7, 128($t3)
    or    $a1, $t3, $zero
    ori   $a2, $zero, 16
    lui   $a3, 0xfe00
1:  sw    $a3, 0($a1)
    sw    $a3, 64($a1)
    or    $a3, $zero, $zero
    addiu $a2, $a2, -1
    bne   $a2, $zero, 1b
    addiu $a1, $a1, 4
    sync
    trial 20, 10, 0
    trial 68, 20, 1
    lui   $v0, 0x4255
    ori   $v0, $v0, 0x5331
.Lcleanup:
    /* Independent final bounded drain even on timeout. Always ACK.
     * An exhausted or still-busy engine invalidates the entire run. */
    ori   $t6, $zero, 16384
5:  lw    $t7, 24($t0)
    nop
    andi  $t8, $t7, 3
    beq   $t8, $zero, 6f
    addiu $t6, $t6, -1
    bne   $t6, $zero, 5b
    nop
6:  sw    $t8, 116($a0)
    sw    $zero, 24($t0)
    sync
    snapshot 120
    sync
    sw    $v0, 0($a0)
    jr    $ra
    ori   $v0, $zero, 1
probe_busy_end:
