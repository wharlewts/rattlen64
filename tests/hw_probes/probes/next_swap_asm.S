/* Interleaved SP status and MI mask writes, CPU delivery disabled.
 * NEC VR4300 U10504EJ7V0UM00 pp. 403-404, CACHE Fill.
 * https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
 * Timing and CPU/RCP phase UNPINNED. See swap_ip2.md.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_swap
    .globl probe_swap_end

    .macro sample gap, mask, spcmd, target, off, command
    ori   $t7, $zero, \mask
    ori   $t8, $zero, \spcmd
    addiu $v1, \target, \off
    ori   $t6, $zero, \command
    jal   .Ldispatch
    /* Only the SP gap 18 and 19 calls use cycle-dependent bases. */
    .if (\off == 16) && (\gap == 18)
    addiu $s0, $s2, 268
    .elseif (\off == 16) && (\gap == 19)
    addiu $s0, $s3, 264
    .else
    addiu $s0, $a1, 332 - 4 * (\gap - 2)
    .endif
    .endm

    .macro ack gap
    sample \gap, 0x556, 16, $t0, 16, 8
    .endm
    .macro raise_sp gap
    sample \gap, 0x556, 8, $t0, 16, 16
    .endm
    .macro disable gap
    sample \gap, 0x556, 16, $t4, 12, 1
    .endm
    .macro enable gap
    sample \gap, 0x555, 16, $t4, 12, 2
    .endm

probe_swap:
    addiu $sp, $sp, -32
    sd    $s0, 0($sp)
    sd    $s1, 8($sp)
    sd    $s2, 16($sp)
    sd    $s3, 24($sp)
    or    $t9, $ra, $zero
    lui   $t0, 0xa404
    lui   $t4, 0xa430
    ori   $t1, $zero, 0x555
    sw    $t1, 12($t4)
    lui   $a1, 0x8000
    ori   $a1, $a1, 0x1740
    b     .Lchoose
    ori   $s1, $zero, 3
.Lcycle:
    /* AB CD DC BA */
    ack 18
    raise_sp 18
    ack 16
    ack 19
    raise_sp 19
    raise_sp 19
    ack 19
    raise_sp 24
    raise_sp 18
    ack 18
    /* BD AC CA DB */
    raise_sp 18
    raise_sp 19
    disable 18
    ack 18
    ack 19
    ack 19
    ack 18
    enable 19
    raise_sp 19
    raise_sp 18
    /* CA DB BD AC */
    ack 19
    ack 18
    raise_sp 16
    raise_sp 19
    raise_sp 18
    raise_sp 18
    raise_sp 19
    ack 24
    ack 18
    ack 19
    /* DC BA AB CD */
    raise_sp 19
    ack 19
    enable 18
    raise_sp 18
    ack 18
    ack 18
    raise_sp 18
    disable 19
    ack 19
    raise_sp 19

    addiu $s1, $s1, -1
    bne   $s1, $zero, .Lchoose
    nop
    ori   $t1, $zero, 0x555
    sw    $t1, 12($t4)
    ori   $t1, $zero, 8
    sw    $t1, 16($t0)
    lui   $t7, 0x5357
    ori   $t7, $t7, 0x5031
    sw    $t7, -480($a0)
    ld    $s2, 16($sp)
    ld    $s3, 24($sp)
    ld    $s0, 0($sp)
    ld    $s1, 8($sp)
    jr    $t9
    addiu $sp, $sp, 32

    .org probe_swap + 0x480, 0
.Lchoose:
    /* 3, 2, 1 remaining cycles give adjustments of 0, 4, 0. */
    xori  $t1, $s1, 2
    sltiu $t1, $t1, 1
    sll   $t1, $t1, 2
    subu  $s2, $a1, $t1
    b     .Lcycle
    addu  $s3, $a1, $t1

    .org probe_swap + 0x570, 0
.Ldispatch:
    or    $a2, $ra, $zero
    .irp offset,0,32,64,96,128,160,192,224,256,288,320,352,384,416
    cache 0x14, \offset($a1)
    .endr
    sync
    jalr  $ra, $a1
    ori   $a3, $zero, 1
    sw    $v0, 4($a0)
    jr    $a2
    addiu $a0, $a0, 4

    /* Keep the entire measured routine byte-identical to next_sled. */
    .org probe_swap + 0x10b0, 0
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
    jr    $s0
    nop
    .rept 62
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
probe_swap_end:
    nop
