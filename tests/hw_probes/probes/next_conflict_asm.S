/* SDK 5.2 rcp.h defines individual commands.
 * https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
 * Combined actions are hypotheses. Elapsed time UNPINNED.
 * CPU interrupt delivery always blocked by IE or EXL. */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_conflict
    .globl probe_conflict_end

    .macro call initial, mi, spcmd, reverse, status
    ori   $a1, $zero, 0x555 + (\initial >> 1)
    ori   $a2, $zero, 8 + 8 * (\initial & 1)
    ori   $a3, $zero, \status
    ori   $t6, $zero, \mi
    ori   $t7, $zero, \spcmd
    jal   .Ltrial
    ori   $t8, $zero, \reverse
    .endm

probe_conflict:
    or    $t9, $ra, $zero
    lui   $t0, 0xa404
    lui   $t4, 0xa430
    ori   $t1, $zero, 0xae
    sw    $t1, 16($t0)
    lui   $t1, 0x4346
    ori   $t1, $t1, 0x4c31
    sw    $t1, 0($a0)

    .irp initial,0,1,2,3
    .irp mi,0,1,2,3
    .irp spcmd,0,8,16,24
    call \initial, \mi, \spcmd, 0, 0
    .endr
    .endr
    .endr
    .irp initial,0,1,2,3
    .irp mi,1,2,3
    .irp spcmd,8,16,24
    call \initial, \mi, \spcmd, 1, 0
    .endr
    .endr
    .endr
    .irp initial,0,1,2,3
    .irp status,2,3,0x402,0x403
    call \initial, 3, 24, 0, \status
    .endr
    .endr

    ori   $t1, $zero, 0x555
    sw    $t1, 12($t4)
    ori   $t1, $zero, 8
    sw    $t1, 16($t0)
    lw    $t1, 8($t4)
    lui   $t1, 0x3400
    mtc0  $t1, $12
    nop
    nop
    nop
    nop
    jr    $t9
    nop

    .macro snapshot shift
    .rept 64
    nop
    .endr
    lw    $t1, 12($t4)
    lw    $t2, 8($t4)
    nop
    nop
    mfc0  $t3, $13
    nop
    andi  $t1, $t1, 63
    andi  $t2, $t2, 1
    sll   $t2, $t2, 6
    or    $t1, $t1, $t2
    andi  $t3, $t3, 0x400
    srl   $t3, $t3, 3
    or    $t1, $t1, $t3
    sll   $t1, $t1, \shift
    or    $v0, $v0, $t1
    .endm

    .org probe_conflict + 0xd70, 0
.Ltrial:
    lui   $t1, 0x3400
    or    $t1, $t1, $a3
    mtc0  $t1, $12
    nop
    nop
    nop
    nop
    or    $v0, $zero, $zero
    sw    $a1, 12($t4)
    sw    $a2, 16($t0)
    snapshot 0
    bne   $t8, $zero, .Lreverse
    nop
    sw    $t6, 12($t4)
    sw    $t7, 16($t0)
    b     .Llate
    nop
.Lreverse:
    sw    $t7, 16($t0)
    sw    $t6, 12($t4)
.Llate:
    snapshot 8
    snapshot 16
    mfc0  $t1, $12
    nop
    andi  $t2, $t1, 3
    sll   $t2, $t2, 24
    andi  $t1, $t1, 0x400
    sll   $t1, $t1, 16
    or    $v0, $v0, $t1
    or    $v0, $v0, $t2
    sw    $v0, 4($a0)
    jr    $ra
    addiu $a0, $a0, 4
probe_conflict_end:
    nop
