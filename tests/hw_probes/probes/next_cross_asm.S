/* Fixed next_phase trial bodies, factorial cache and pre-store controls.
 * NEC U10504EJ7V0UM00 pp. 403-404, CACHE Fill I and Hit_Invalidate I.
 * https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
 * CPU/RCP phase and IP2 latency UNPINNED. */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_cross
    .globl probe_cross_end

probe_cross:
    or    $t9, $ra, $zero
    lui   $t0, 0xa404
    lui   $t4, 0xa430
    lui   $t7, 0x4352
    ori   $t7, $t7, 0x5331
    sw    $t7, 0($a0)
    .irp addr,0x2000,0x2500,0x14c0,0x1740,0x1d80,0x1ec0
    lui   $a1, 0x8000
    ori   $a1, $a1, \addr
    jal   .Ldispatch
    nop
    .endr
    jr    $t9
    nop

    .org probe_cross + 0xf0, 0
.Lfill:
    .irp offset,0,32,64,96,128,160,192,224,256,288
    cache 0x14, \offset($a1)
    .endr
    jr    $ra
    sync

    .macro sample line, second, third
    jal   .Lfill
    nop
    .if \line
    cache 0x10, 64($a1)
    .else
    nop
    .endif
    .if \second
    cache 0x10, 96($a1)
    .else
    nop
    .endif
    .if \third
    cache 0x10, 128($a1)
    .else
    nop
    .endif
    sync
    jalr  $ra, $a1
    nop
    sw    $v0, 4($a0)
    addiu $a0, $a0, 4
    .endm

    .org probe_cross + 0x170, 0
.Ldispatch:
    or    $a2, $ra, $zero
    .irp target,48,44,40,48
    addiu $t6, $a1, \target
    sample 0, 0, 0
    sample 1, 0, 0
    sample 0, 1, 0
    sample 0, 0, 1
    sample 1, 1, 1
    .endr
    jr    $a2
    nop

    .macro trial addr, gap, offset
    .org probe_cross + (\addr - 0x690), 0
    ori   $t7, $zero, 0xae
    sw    $t7, 16($t0)            /* halt, acknowledge SP */
    ori   $t7, $zero, 0x556
    sw    $t7, 12($t4)            /* enable SP alone */
    lw    $t8, 12($t4)
    ori   $t7, $zero, 16
    sw    $t7, 16($t0)
    lw    $t8, 8($t4)             /* order SP assertion before sample */
    jr    $t6
    nop
    .rept 5 + (\offset - 8) / 4
    nop
    .endr
    mfc0  $t1, $13
    nop
    ori   $t7, $zero, 1
    sw    $t7, 12($t4)
    .rept \gap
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
    ori   $t7, $zero, 8
    sw    $t7, 16($t0)            /* acknowledge before repeating */
    andi  $v0, $t8, 0x400
    andi  $t1, $t1, 0x400
    srl   $t1, $t1, 1
    or    $v0, $v0, $t1
    andi  $t5, $t5, 0x400
    sll   $t5, $t5, 1
    or    $v0, $v0, $t5
    andi  $t2, $t2, 1
    or    $v0, $v0, $t2
    andi  $t3, $t3, 0x3f
    sll   $t3, $t3, 1
    jr    $ra
    or    $v0, $v0, $t3
    .endm

    /* Preserve SW and MFC0 addresses from next_gap and next_fine. */
    trial 0x14c0,  6, 28
    trial 0x1740,  7, 28
    trial 0x1d80, 11,  8
    trial 0x1ec0, 11, 28
    trial 0x2000,  3,  8
    trial 0x2500,  4,  8
probe_cross_end:
