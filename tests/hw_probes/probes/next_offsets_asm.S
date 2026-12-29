/* Hold eight executed instructions between the MI read and mask SW.
 * NEC VR4300 U10504EJ7V0UM00 pp. 403-404, CACHE Fill and Hit_Invalidate.
 * https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
 * Elapsed timing and CPU/RCP phase UNPINNED. */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_offsets
    .globl probe_offsets_end

probe_offsets:
    or    $t9, $ra, $zero
    lui   $t0, 0xa404
    lui   $t4, 0xa430
    lui   $t7, 0x4f46
    ori   $t7, $t7, 0x5331
    sw    $t7, 0($a0)
    lui   $a1, 0x8000
    ori   $a1, $a1, 0x1100
    .irp offset,0,4,12,20,24
    .rept 5
    jal   .Ldispatch
    addiu $t6, $a1, 40 + \offset
    .endr
    .endr
    jr    $t9
    nop

    .org probe_offsets + 0x170, 0
.Lfill:
    .irp offset,0,32,64,96,128,160,192,224,256,288
    cache 0x14, \offset($a1)
    .endr
    jr    $ra
    sync

    .macro sample first, second
    jal   .Lfill
    nop
    .if \first
    cache 0x10, 96($a1)
    .else
    nop
    .endif
    .if \second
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

    .org probe_offsets + 0x270, 0
.Ldispatch:
    or    $a2, $ra, $zero
    sample 0, 0
    sample 1, 0
    sample 0, 1
    sample 1, 1
    jr    $a2
    addiu $a1, $a1, 320

    .macro trial addr, gap, offset
    .org probe_offsets + (\addr - 0x690), 0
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
    .rept 3 + \offset / 4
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

    .set base, 0x1100
    .macro sweep offset, gaps:vararg
    .irp gap,\gaps
    trial base, \gap, \offset
    .set base, base + 320
    .endr
    .endm

    sweep  0, 5, 6, 7, 11, 12
    sweep  4, 4, 5, 6, 11, 12
    sweep 12, 2, 3, 4, 10, 11
    sweep 20, 0, 1, 2,  8,  9
    sweep 24, 0, 1, 2,  7,  8
probe_offsets_end:
    nop
