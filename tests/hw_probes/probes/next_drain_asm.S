/* Matched MMIO load/store windows. No DMA or CPU delivery.
 * SDK 5.2 rcp.h MI_INTR_MASK and SP_STATUS commands
 * https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
 * VR4300 U10504EJ7V0UM00 pp. 403-404, CACHE Fill. Timing UNPINNED.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_drain
    .globl probe_drain_end

    .macro sample target, off, value, slot
    addiu $v1, \target, \off
    ori   $t6, $zero, \value
    jal   .Lsample
    addiu $a1, $s0, \slot
    .endm

    .macro clear
    ori   $t1, $zero, 0x555
    sw    $t1, 12($t4)
    ori   $t1, $zero, 8
    sw    $t1, 16($t0)
    .endm

    .macro late
    .rept 48
    nop
    .endr
    lw    $t2, 8($t4)
    lw    $t3, 12($t4)
    nop
    mfc0  $t5, $13
    andi  $t2, $t2, 1
    andi  $t3, $t3, 63
    andi  $t5, $t5, 0x400
    sll   $t2, $t2, 6
    srl   $t5, $t5, 3
    or    $t2, $t2, $t3
    or    $t2, $t2, $t5
    .endm

probe_drain:
    addiu $sp, $sp, -32
    sd    $s0, 0($sp)
    sd    $s1, 8($sp)
    sd    $s2, 16($sp)
    sd    $ra, 24($sp)
    lui   $t0, 0xa404
    lui   $t4, 0xa430
    mfc0  $t1, $12
    lw    $t2, 16($t0)
    andi  $t1, $t1, 7
    bne   $t1, $zero, .Lreturn
    andi  $t2, $t2, 1
    beq   $t2, $zero, .Lreturn
    nop
    or    $s2, $a0, $zero
    addiu $a0, $a0, 8
    lui   $s0, 0x8000
    ori   $s0, $s0, 0x1000
    ori   $s1, $zero, 24
.Lloop:
    sample $t0, 16, 8, 0
    sample $t0, 16, 8, 256
    sample $t4, 12, 1, 0
    sample $t4, 12, 1, 256
    addiu $s1, $s1, -1
    bne   $s1, $zero, .Lloop
    addiu $s0, $s0, 512
    lui   $t1, 0x4452
    ori   $t1, $t1, 0x4e31
    sw    $t1, 0($s2)
.Lcleanup:
    clear
    late
    sw    $t2, 4($s2)
.Lreturn:
    ld    $s0, 0($sp)
    ld    $s1, 8($sp)
    ld    $s2, 16($sp)
    ld    $ra, 24($sp)
    jr    $ra
    addiu $sp, $sp, 32

.Lsample:
    or    $t9, $ra, $zero
    clear
    ori   $t1, $zero, 16
    sw    $t1, 16($t0)
    ori   $t1, $zero, 0x556
    sw    $t1, 12($t4)
    .irp offset,0,32,64,96,128,160,192,224
    cache 0x14, \offset($a1)
    .endr
    sync
    late
    /* Require MI mask = SP alone, MI.SP = 1 and IP2 high. */
    xori  $t2, $t2, 0xc1
    bne   $t2, $zero, .Lcleanup
    nop
    jalr  $ra, $a1
    ori   $t7, $zero, 63
    late
    andi  $a3, $a3, 0x400
    srl   $a3, $a3, 2
    andi  $t7, $t7, 63
    sll   $t7, $t7, 10
    srl   $t1, $v0, 16
    sltu  $t1, $zero, $t1
    sll   $t1, $t1, 9
    sll   $v0, $v0, 16
    or    $v0, $v0, $t1
    or    $v0, $v0, $t7
    or    $v0, $v0, $a3
    or    $v0, $v0, $t2
    sw    $v0, 0($a0)
    jr    $t9
    addiu $a0, $a0, 4

    /* Identical slot offsets for every store or NOP, and for each
     * read or NOP at a given gap. All eight lines prefilled. */
    .macro window gap, read, store
    mfc0  $a2, $9
    nop
    nop
    .if \store
    sw    $t6, 0($v1)
    .else
    nop
    .endif
    .rept \gap
    nop
    .endr
    .if \read == 1
    lw    $t7, 8($t4)
    .elseif \read == 2
    lw    $t7, 12($t4)
    .elseif \read == 3
    lw    $t7, 16($t0)
    .else
    nop
    .endif
    nop
    mfc0  $a3, $13
    nop
    mfc0  $v0, $9
    nop
    jr    $ra
    subu  $v0, $v0, $a2
    .rept 52 - \gap
    nop
    .endr
    .endm

    .org probe_drain + 0x970, 0
    .irp gap,0,4,8,12,16,32
    .irp read,0,1,2,3
    window \gap, \read, 0
    window \gap, \read, 1
    .endr
    .endr
probe_drain_end:
    nop
