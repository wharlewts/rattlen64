/* All six MI_INTR_MASK command pairs. SDK 5.2 rcp.h lines 452-480.
 * https://ultra64.ca/files/documentation/online-manuals/man-v5-2/allman52/header/rcp.htm
 * https://n64brew.dev/wiki/MIPS_Interface describes coincident pairs
 * as preserving their prior state. Test each 12-bit command independently
 * with IE clear. Only readback is measured. CPU latency UNPINNED. */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_maskall
    .globl probe_maskall_end

    .macro readback
    sw    $t2, 12($t0)              /* Force all lanes to this initial mask */
    lw    $t8, 12($t0)
    sw    $v1, 12($t0)              /* Tested command */
    lw    $t9, 12($t0)
    lw    $v0, 12($t0)
    andi  $t8, $t8, 63
    andi  $t9, $t9, 63
    andi  $v0, $v0, 63
    .endm

    .macro packed dest
    sll   $v1, $v1, 18
    sll   $t8, $t8, 12
    sll   $t9, $t9, 6
    or    $v1, $v1, $t8
    or    $v0, $v0, $t9
    or    \dest, $v1, $v0
    .endm

    .macro capture command
    jal   .Lraw
    ori   $v1, $zero, \command
    .endm

probe_maskall:
    addiu $sp, $sp, -32
    sw    $ra, 0($sp)
    sw    $s0, 4($sp)
    sw    $s1, 8($sp)
    sw    $s2, 12($sp)
    sw    $s3, 16($sp)
    lui   $t0, 0xa430
    lui   $t1, 0x3400
    mtc0  $t1, $12
    nop
    nop
    nop
    nop
    mfc0  $t1, $12
    addiu $a1, $a0, 16
    sw    $t1, 4($a0)

    /* Raw rows. Initial masks 0, 63, 21 and 42. The last six commands
     * flip every other lane while each selected lane receives both bits. */
    .irp force,0x555,0xaaa,0x666,0x999
    ori   $t2, $zero, \force
    capture 0x555
    capture 0xaaa
    capture 0xfff
    .irp both,3,12,48,192,768,3072
    capture \both
    .endr
    .irp both,3,12,48,192,768,3072
    capture ((0xfff ^ \force) | \both)
    .endr
    .endr

    /* Enumerate each mask and each pair of six-bit clear and set sets.
     * Sparse counters increment modulo 64 in alternating bit positions.
     * State is forced anew before every single command. */
    or    $s3, $zero, $zero          /* Total failures */
    or    $t1, $zero, $zero          /* Initial mask */
    or    $t3, $zero, $zero          /* Initial mask spread across even bits */
.Lstate:
    addiu $t2, $t3, 0x555
    or    $s0, $zero, $zero          /* Executed commands */
    or    $s1, $zero, $zero          /* Sum of first observations */
    or    $s2, $zero, $zero          /* First discrepancy with bit 31 set */
    or    $t4, $zero, $zero          /* Clear bits */
    or    $t6, $zero, $zero          /* Even bits of command */
.Lclear:
    or    $t5, $zero, $zero          /* Set bits */
    or    $t7, $zero, $zero          /* Odd bits of command */
.Lset:
    or    $v1, $t6, $t7
    readback
    /* Change only the lanes with exactly one command bit set. */
    xor   $a2, $t4, $t5
    xor   $a3, $t1, $t5
    and   $a2, $a2, $a3
    xor   $a2, $a2, $t1
    xor   $a3, $t8, $t1
    xor   $a2, $a2, $t9
    or    $a2, $a2, $a3
    xor   $a3, $t9, $v0
    or    $a2, $a2, $a3
    addiu $s0, $s0, 1
    beq   $a2, $zero, .Ladvance
    addu  $s1, $s1, $t9
    bne   $s2, $zero, .Ladvance
    addiu $s3, $s3, 1
    packed $s2
    lui   $a2, 0x8000
    or    $s2, $s2, $a2
.Ladvance:
    addiu $t7, $t7, -0xaaa
    andi  $t7, $t7, 0xaaa
    addiu $t5, $t5, 1
    sltiu $a2, $t5, 64
    bne   $a2, $zero, .Lset
    nop
    addiu $t6, $t6, -0x555
    andi  $t6, $t6, 0x555
    addiu $t4, $t4, 1
    sltiu $a2, $t4, 64
    bne   $a2, $zero, .Lclear
    nop
    bne   $s2, $zero, .Lsave
    sll   $s0, $s0, 18
    or    $s2, $s0, $s1
.Lsave:
    sw    $s2, 0($a1)
    addiu $t3, $t3, -0x555
    andi  $t3, $t3, 0x555
    addiu $t1, $t1, 1
    sltiu $a2, $t1, 64
    bne   $a2, $zero, .Lstate
    addiu $a1, $a1, 4

    ori   $t2, $zero, 0x555
    sw    $t2, 12($t0)
    lw    $t2, 12($t0)
    andi  $t2, $t2, 63
    lui   $t3, 0x4d41
    or    $t3, $t3, $t2
    sw    $t3, 0($a0)
    sw    $s3, 12($a0)
    mfc0  $t1, $12
    lw    $ra, 0($sp)
    sw    $t1, 8($a0)
    lw    $s0, 4($sp)
    lw    $s1, 8($sp)
    lw    $s2, 12($sp)
    lw    $s3, 16($sp)
    jr    $ra
    addiu $sp, $sp, 32
.Lraw:
    readback
    packed $v0
    sw    $v0, 0($a1)
    jr    $ra
    addiu $a1, $a1, 4
probe_maskall_end:
