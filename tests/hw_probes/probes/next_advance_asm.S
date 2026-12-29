/* Offline serialized SI WR64B. https://n64brew.dev/wiki/Joybus_Protocol
 * https://ultra64.ca/files/documentation/online-manuals/man-v5-2/allman52/header/rcp.htm
 * PIF offset 0 receives FE followed by 63 zeros (including control).
 * No RD64B. Only a confirmed completion and ACK permit another write.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_advance
    .globl probe_advance_end

    .macro reject reg
    bne   \reg, $zero, .Lreject
    nop
    .endm

    .macro snapshot offset, done
    lw    $t6, 24($t0)
    lw    $t7, 8($t1)
    andi  $t6, $t6, 0x100b
    andi  $t7, $t7, 2
    sw    $t6, \offset($a0)
    sw    $t7, (\offset+4)($a0)
    .if \done
    xori  $t6, $t6, 0x1000
    xori  $t7, $t7, 2
    .endif
    or    $t6, $t6, $t7
    reject $t6
    .endm

    .macro read_addr offset
    lw    $t6, 0($t0)
    nop
    sw    $t6, \offset($a0)
    .endm

    .macro set_addr offset
    sw    $t2, 0($t0)
    sync
    read_addr \offset
    xor   $t6, $t6, $t2
    reject $t6
    .endm

    .macro check_frame save
    lw    $t6, -4($t3)
    lw    $t7, 64($t3)
    .if \save
    sw    $t6, 36($a0)
    sw    $t7, 40($a0)
    .endif
    xori  $t6, $t6, 0x1357
    xori  $t7, $t7, 0x2468
    or    $t9, $t6, $t7
    or    $a1, $t3, $zero
    ori   $a2, $zero, 16
    lui   $a3, 0xfe00
1:  lw    $t6, 0($a1)
    nop
    xor   $t6, $t6, $a3
    or    $t9, $t9, $t6
    or    $a3, $zero, $zero
    addiu $a2, $a2, -1
    bne   $a2, $zero, 1b
    addiu $a1, $a1, 4
    .if \save
    sw    $t9, 44($a0)
    .endif
    reject $t9
    .endm

    .macro trial hi, lo
    lui   $t2, \hi
    ori   $t2, $t2, \lo
    lui   $t3, 0xa000
    or    $t3, $t3, $t2
    ori   $t6, $zero, 0x1357
    ori   $t7, $zero, 0x2468
    sw    $t6, -4($t3)
    sw    $t7, 64($t3)
    or    $a1, $t3, $zero
    ori   $a2, $zero, 16
    lui   $a3, 0xfe00
1:  sw    $a3, 0($a1)
    or    $a3, $zero, $zero
    addiu $a2, $a2, -1
    bne   $a2, $zero, 1b
    addiu $a1, $a1, 4
    sync
    check_frame 0
    snapshot 0, 0
    set_addr 8
    sw    $t4, 16($t0)
    lw    $t6, 24($t0)
    lw    $t5, 0($t0)
    lw    $t7, 24($t0)
    andi  $t6, $t6, 0x100b
    andi  $t7, $t7, 0x100b
    sw    $t6, 12($a0)
    sw    $t5, 16($a0)
    sw    $t7, 20($a0)
    /* Only 1* followed by 0x1000 is legal. */
    xori  $t8, $t6, 1
    beq   $t8, $zero, 2f
    xori  $t8, $t6, 0x1000
    reject $t8
    xori  $t8, $t7, 0x1000
    reject $t8
2:  ori   $t9, $zero, 16384
3:  xori  $t8, $t7, 0x1000
    beq   $t8, $zero, 4f
    xori  $t8, $t7, 1
    reject $t8
    lw    $t7, 24($t0)
    addiu $t9, $t9, -1
    bne   $t9, $zero, 3b
    andi  $t7, $t7, 0x100b
    xori  $t8, $t7, 0x1000
    reject $t8
4:  snapshot 24, 1
    read_addr 32
    check_frame 1
    read_addr 48
    sw    $zero, 24($t0)
    sync
    snapshot 52, 0
    read_addr 60
    .rept 16
    nop
    .endr
    read_addr 64
    addiu $a0, $a0, 68
    .endm

probe_advance:
    or    $v1, $a0, $zero
    lui   $t0, 0xa480
    lui   $t1, 0xa430
    lui   $t4, 0x1fc0
    ori   $t4, $t4, 0x07c0
    snapshot 4, 0
    addiu $a0, $a0, 12
    trial 0x002b, 0x0100
    trial 0x002d, 0xffc0
    trial 0x0031, 0x07c0
    trial 0x0028, 0x4040
    lui   $t2, 0x0027
    ori   $t2, $t2, 0x5480
    set_addr 0
    snapshot 4, 0
    lui   $v0, 0x4144
    ori   $v0, $v0, 0x5631
    jr    $ra
    sw    $v0, 0($v1)
.Lreject:
    /* Never reissue. Drain and acknowledge only if idle. No success tag. */
    ori   $t9, $zero, 16384
5:  lw    $t6, 24($t0)
    nop
    andi  $t6, $t6, 3
    beq   $t6, $zero, 6f
    addiu $t9, $t9, -1
    bne   $t9, $zero, 5b
    nop
    jr    $ra
    nop
6:  sw    $zero, 24($t0)
    sync
    jr    $ra
    nop
probe_advance_end:
