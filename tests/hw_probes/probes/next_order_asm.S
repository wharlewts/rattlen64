/* NEC VR4300 U10504EJ7V0UM00 pp. 76, 120, 254, 403-404, 524.
 * https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
 * Identical SW, Cause sample and load PCs across the data choices.
 * Both jumps have delay slots. Elapsed clocks and phase UNPINNED. */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_order
    .globl probe_order_end

    .macro select arm, inv, data, off
    addiu $a1, $s2, \inv
    addiu $s1, \data, \off
    lui   $s0, 0x8000
    jal   .Ldispatch
    ori   $s0, $s0, \arm
    .endm

probe_order:
    addiu $sp, $sp, -48
    sd    $s0, 0($sp)
    sd    $s1, 8($sp)
    sd    $s2, 16($sp)
    sd    $s3, 24($sp)
    sd    $s4, 32($sp)
    sd    $s5, 40($sp)
    or    $t9, $ra, $zero
    lui   $t0, 0xa404
    lui   $t4, 0xa430
    lui   $s2, 0x802b
    lui   $t5, 0xa02b
    cache 0x11, 0($s2)
    cache 0x11, 16($s2)
    ori   $t1, $zero, 0x1234
    sw    $t1, 0($t5)
    sw    $t1, 16($t5)
    lw    $t1, 0($t5)
    nop
    sw    $t1, 0($a0)
    ori   $s3, $zero, 384
    ori   $s4, $zero, 3
    lui   $s5, 0x8000
    ori   $s5, $s5, 0x1400
    .irp base,0x1800,0x1a00,0x1c00
    select \base,        16, $s2, 0
    select \base+0x20,   16, $s2, 0
    select \base+0x40,   16, $s2, 0
    select \base+0x40,    0, $s2, 0
    select \base+0x40,   16, $t5, 0
    select \base+0x40,   16, $t4, 12
    select \base+0x40,   16, $t4, 8
    select \base+0x40,   16, $t0, 16
    select \base+0x60,   16, $s2, 0
    select \base+0x80,   16, $s2, 0
    .endr

    ori   $t1, $zero, 0x555
    sw    $t1, 12($t4)
    ori   $t1, $zero, 8
    sw    $t1, 16($t0)
    ld    $s0, 0($sp)
    ld    $s1, 8($sp)
    ld    $s2, 16($sp)
    ld    $s3, 24($sp)
    ld    $s4, 32($sp)
    ld    $s5, 40($sp)
    jr    $t9
    addiu $sp, $sp, 48

    .org probe_order + 0x470, 0
.Lfill:
    lw    $t1, 0($s2)
    lw    $t2, 16($s2)
    cache 0x11, 0($a1)
    .irp offset,0,32,64,96,128,160,192,224
    cache 0x14, \offset($s5)
    .endr
    cache 0x14, 0($s0)
    jr    $ra
    sync

    .macro action mask, spcmd, target, off, command
    jal   .Lfill
    nop
    ori   $t7, $zero, \mask
    ori   $t8, $zero, \spcmd
    addiu $v1, \target, \off
    ori   $t6, $zero, \command
    jalr  $ra, $s5
    nop
    sw    $v0, 4($a0)
    sw    $v1, 8($a0)
    addiu $a0, $a0, 8
    .endm

    .org probe_order + 0x570, 0
.Ldispatch:
    or    $a2, $ra, $zero
    action 0x556, 16, $t4, 12, 1
    action 0x555, 16, $t4, 12, 2
    action 0x556, 16, $t0, 16, 8
    action 0x556,  8, $t0, 16, 16
    jr    $a2
    lui   $t5, 0xa02b

    .org probe_order + 0xd70, 0
.Ltrial:
    ori   $t2, $zero, 0xae
    sw    $t2, 16($t0)
    sw    $t7, 12($t4)
    sw    $t8, 16($t0)
    lw    $v0, 12($t4)
    lw    $t8, 8($t4)
    andi  $v0, $v0, 63
    sll   $v0, $v0, 12
    andi  $t8, $t8, 1
    sll   $t8, $t8, 7
    or    $v0, $v0, $t8
    .rept 4
    nop
    .endr
    mfc0  $t1, $13
    nop
    nop
    sw    $t6, 0($v1)
    jr    $s0
    or    $v1, $zero, $zero
    .rept 14
    nop
    .endr
.Lsample:
    mfc0  $t8, $13
    nop
    lw    $t2, 8($t4)
    lw    $t3, 12($t4)
    nop
    nop
    mfc0  $t5, $13
    nop
    andi  $t8, $t8, 0x400
    or    $v0, $v0, $t8
    andi  $t1, $t1, 0x400
    srl   $t1, $t1, 1
    or    $v0, $v0, $t1
    andi  $t5, $t5, 0x400
    sll   $t5, $t5, 1
    or    $v0, $v0, $t5
    andi  $t2, $t2, 1
    or    $v0, $v0, $t2
    andi  $t3, $t3, 63
    sll   $t3, $t3, 1
    jr    $ra
    or    $v0, $v0, $t3

    .macro arms base, padding
    .org probe_order + (\base - 0x690), 0
    nop
    nop
    j     .Lsample - \padding
    nop
    .org probe_order + (\base - 0x690 + 32), 0
    sync
    nop
    j     .Lsample - \padding
    nop
    .org probe_order + (\base - 0x690 + 64), 0
    lw    $v1, 0($s1)
    nop
    j     .Lsample - \padding
    nop
    .org probe_order + (\base - 0x690 + 96), 0
    dmultu $s3, $s4
    mflo  $v1
    j     .Lsample - \padding
    nop
    .org probe_order + (\base - 0x690 + 128), 0
    divu  $zero, $s3, $s4
    mflo  $v1
    j     .Lsample - \padding
    nop
    .endm

    arms 0x1800, 0
    arms 0x1a00, 28
    arms 0x1c00, 56
probe_order_end:
    nop
