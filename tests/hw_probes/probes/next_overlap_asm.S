/* EMUX-only SI regression. No writes to PIF RAM, no controller packets.
 * Source 0x1fc00000..3f selects the model's synthetic zero-filled window.
 * https://n64brew.dev/wiki/Serial_Interface
 * SDK rcp.h 823-852, SI_STATUS. Timings UNPINNED.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_overlap
    .globl probe_overlap_end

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

    .macro snapshot off
    lw    $t7, 24($t0)
    lw    $t8, 8($t1)
    andi  $t7, $t7, 0x100b
    andi  $t8, $t8, 2
    sw    $t7, \off($a0)
    sw    $t8, (\off+4)($a0)
    .endm

    .macro guards
    lw    $t6, -4($t3)
    lw    $t7, 64($t3)
    xori  $t6, $t6, 0x1357
    xori  $t7, $t7, 0x2468
    or    $t6, $t6, $t7
    .endm

    .macro trial base, addr, stage, overlap
    /* Fill 16 poison words in guarded, aligned, uncached scratch. */
    lui   $t2, 0x002b
    ori   $t2, $t2, \addr
    lui   $t3, 0xa000
    or    $t3, $t3, $t2
    ori   $t6, $zero, 0x1357
    ori   $t7, $zero, 0x2468
    sw    $t6, -4($t3)
    sw    $t7, 64($t3)
    or    $a1, $t3, $zero
    ori   $a2, $zero, 16
    addiu $a3, $zero, -1
1:  sw    $a3, 0($a1)
    addiu $a2, $a2, -1
    bne   $a2, $zero, 1b
    addiu $a1, $a1, 4
    sync
    guards
    reject $t6, \stage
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
    sw    $t4, 4($t0)
    lw    $t7, 24($t0)
    nop
    andi  $t7, $t7, 0x100b
    .if \overlap
    /* Exactly one extra read to the same source and destination.
     * Issue only on pure DMA_BUSY. Immediate completion skips this. */
    xori  $t8, $t7, 1
    bne   $t8, $zero, 3f
    nop
    sw    $t4, 4($t0)
    ori   $t5, $zero, 1
3:
    .endif
    lw    $t8, 24($t0)
    sw    $t7, (\base+4)($a0)
    sw    $t5, (\base+8)($a0)
    andi  $t8, $t8, 0x100b
    sw    $t8, (\base+12)($a0)
    .if !\overlap
    andi  $t6, $t7, 10
    andi  $t8, $t8, 10
    or    $t6, $t6, $t8
    reject $t6, (\stage+3)
    .endif
    idle (\stage+4)
    snapshot (\base+16)
    .if \overlap
    andi  $t7, $t7, 0x1003
    .endif
    xori  $t7, $t7, 0x1000
    xori  $t8, $t8, 2
    or    $t6, $t7, $t8
    reject $t6, (\stage+5)
    lw    $t6, -4($t3)
    lw    $t7, 64($t3)
    sw    $t6, (\base+24)($a0)
    sw    $t7, (\base+28)($a0)
    xori  $t6, $t6, 0x1357
    xori  $t7, $t7, 0x2468
    or    $t6, $t6, $t7
    reject $t6, (\stage+6)
    /* Report only whether all 16 payload words equal zero. */
    or    $a1, $t3, $zero
    ori   $a2, $zero, 16
    or    $a3, $zero, $zero
4:  lw    $t6, 0($a1)
    addiu $a2, $a2, -1
    or    $a3, $a3, $t6
    bne   $a2, $zero, 4b
    addiu $a1, $a1, 4
    sltu  $a3, $zero, $a3
    sw    $a3, (\base+32)($a0)
    reject $a3, (\stage+7)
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

probe_overlap:
    /* Redundant EMUX gate before touching any SI address. */
    or    $t0, $zero, $zero
    .word 0x42800060
    bne   $t0, $zero, 1f
    nop
    jr    $ra
    nop
1:  lui   $t0, 0xa480
    lui   $t1, 0xa430
    lui   $t4, 0x1fc0
    snapshot 4
    andi  $t6, $t7, 8
    reject $t6, 1
    idle 2
    sw    $zero, 24($t0)
    sync
    snapshot 12
    or    $t6, $t7, $t8
    reject $t6, 3
    trial 20, 0x0100, 10, 0
    trial 68, 0x0200, 20, 1
    lui   $v0, 0x4f56
    ori   $v0, $v0, 0x4c31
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
    jr    $ra
    sw    $v0, 0($a0)
probe_overlap_end:
