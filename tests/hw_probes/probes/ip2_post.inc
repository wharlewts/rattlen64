/* NEC VR4300 U10504EJ7V0UM00 §4.9 and pp. 403-404.
 * https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
 * Same mask and source transitions as next_edges with resident code.
 * Timing, clock phase and branch cost UNPINNED.
 */
#if SLED
#define KERNEL probe_sled
#define END_KERNEL probe_sled_end
#else
#define KERNEL probe_post
#define END_KERNEL probe_post_end
#endif
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl KERNEL
    .globl END_KERNEL

    .macro call address, gap
    lui   $a1, 0x8000
    ori   $a1, $a1, \address
    jal   .Ldispatch
    addiu $s0, $a1, 332 - 4 * (\gap - 2)
    .endm

KERNEL:
    addiu $sp, $sp, -16
    sd    $s0, 0($sp)
    or    $t9, $ra, $zero
    lui   $t0, 0xa404
    lui   $t4, 0xa430
    ori   $t1, $zero, 0x555
    sw    $t1, 12($t4)
#if SLED
    lui   $t7, 0x534c
    ori   $t7, $t7, 0x4431
    sw    $t7, 0($a0)
    .irp gap,2,4,6,8,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,36,48,64
    call  0x1740, \gap
    .endr
#else
    lui   $t7, 0x504f
    ori   $t7, $t7, 0x5331
    sw    $t7, 0($a0)
    call  0x1100, 0
    call  0x1900, 1
    call  0x1ac0, 2
    call  0x1240, 3
    call  0x1380, 4
    call  0x1c80, 5
    call  0x1e40, 6
    call  0x2000, 7
    call  0x21c0, 8
    call  0x2380, 9
    call  0x14c0, 10
    call  0x2540, 11
    call  0x1600, 12
    call  0x2700, 13
    call  0x28c0, 14
    call  0x2a80, 15
    call  0x1740, 16
    call  0x2c40, 18
    call  0x2e00, 20
    call  0x2fc0, 22
    call  0x3180, 24
    call  0x3340, 26
    call  0x3500, 28
    call  0x36c0, 29
    call  0x3880, 30
    call  0x3a40, 31
    call  0x3c00, 32
    call  0x3dc0, 36
    call  0x3f80, 48
    call  0x4140, 64
#endif
    ori   $t1, $zero, 0x555
    sw    $t1, 12($t4)
    ori   $t1, $zero, 8
    sw    $t1, 16($t0)
    ld    $s0, 0($sp)
    jr    $t9
    addiu $sp, $sp, 16

    .org KERNEL + 0x270, 0
.Lfill:
    .irp offset,0,32,64,96,128,160,192,224,256,288,320,352,384,416
    cache 0x14, \offset($a1)
    .endr
    jr    $ra
    sync

    .macro action mask, spcmd, target, off, command
    jal   .Lfill
    ori   $a3, $zero, 1
    ori   $t7, $zero, \mask
    ori   $t8, $zero, \spcmd
    addiu $v1, \target, \off
    ori   $t6, $zero, \command
    nop
    sync
    jalr  $ra, $a1
    nop
    sw    $v0, 4($a0)
    addiu $a0, $a0, 4
    .endm

    .org KERNEL + 0x370, 0
.Ldispatch:
    or    $a2, $ra, $zero
    action 0x556, 16, $t4, 12, 1
    action 0x555, 16, $t4, 12, 2
    action 0x556, 16, $t0, 16, 8
    action 0x556,  8, $t0, 16, 16
    jr    $a2
    nop

    .macro trial addr, gap
    .org KERNEL + (\addr - 0x690), 0
    ori   $t2, $zero, 0xae
    sw    $t2, 16($t0)
    sw    $t7, 12($t4)
    sw    $t8, 16($t0)
    lw    $v0, 12($t4)
    lw    $t8, 8($t4)
    andi  $v0, $v0, 63
    sll   $v0, $v0, 24
    and   $t8, $t8, $a3
    sll   $t8, $t8, 16
    or    $v0, $v0, $t8
    .rept 4
    nop
    .endr
    mfc0  $t1, $13
    nop
    nop
    sw    $t6, 0($v1)
#if SLED
    jr    $s0
    nop
    .rept 62
#else
    .rept \gap
#endif
    nop
    .endr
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
    and   $t2, $t2, $a3
    sltu  $t2, $zero, $t2
    or    $v0, $v0, $t2
    andi  $t3, $t3, 63
    sll   $t3, $t3, 1
    jr    $ra
    or    $v0, $v0, $t3
    .endm

#if SLED
    trial 0x1740, 64
#else
    trial 0x1100,  0
    trial 0x1240,  3
    trial 0x1380,  4
    trial 0x14c0, 10
    trial 0x1600, 12
    trial 0x1740, 16

    .set base, 0x1900
    .irp gap,1,2,5,6,7,8,9,11,13,14,15,18,20,22,24,26,28,29,30,31,32,36,48,64
    trial base, \gap
    .set base, base + 448
    .endr
#endif
END_KERNEL:
    nop
