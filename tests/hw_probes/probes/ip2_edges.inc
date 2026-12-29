/* NEC VR4300 U10504EJ7V0UM00 pp. 403-404, CACHE.
 * Nintendo SDK 5.2 MI_INTR_MASK_REG, SP_STATUS_REG, DPC_STATUS_REG.
 * https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
 * IP2 latency and CPU/RCP phase UNPINNED. All commands use the same
 * measured SW and MFC0 PCs for a given gap. CPU interrupts remain off.
 */
#if HOLDOUT
#define KERNEL probe_predict
#define END_KERNEL probe_predict_end
#define EXTRA 2
#else
#define KERNEL probe_edges
#define END_KERNEL probe_edges_end
#define EXTRA 0
#endif
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl KERNEL
    .globl END_KERNEL

KERNEL:
    or    $t9, $ra, $zero
    lui   $t0, 0xa404
    lui   $t4, 0xa430
    ori   $t1, $zero, 0x555
    sw    $t1, 12($t4)
#if HOLDOUT
    /* Latch one DP interrupt. Leave it pending throughout, masked
     * during the SP trials. Fail closed on a stale or missing event. */
    ori   $t1, $zero, 0x800
    sw    $t1, 0($t4)
    lw    $t1, 8($t4)
    andi  $t1, $t1, 32
    bne   $t1, $zero, .Lcleanup
    sw    $t1, 0($a0)
    lui   $t2, 0xa025
    lui   $t1, 0xe900
    sw    $t1, 0($t2)
    sw    $zero, 4($t2)
    sync
    lui   $t2, 0xa410
    ori   $t1, $zero, 0x15
    sw    $t1, 12($t2)
    lui   $t1, 0x0025
    sw    $t1, 0($t2)
    addiu $t1, $t1, 8
    sw    $t1, 4($t2)
    lui   $t3, 8
1:  lw    $t1, 8($t4)
    andi  $t1, $t1, 32
    bne   $t1, $zero, 2f
    addiu $t3, $t3, -1
    bne   $t3, $zero, 1b
    nop
    b     .Lcleanup
    nop
2:  lui   $t7, 0x5052
    ori   $t7, $t7, 0x4431
#else
    lui   $t7, 0x4544
    ori   $t7, $t7, 0x4731
#endif
    sw    $t7, 0($a0)
    .irp addr,0x1100,0x1240,0x1380,0x14c0,0x1600,0x1740
    lui   $a1, 0x8000
    ori   $a1, $a1, \addr
    jal   .Ldispatch
    nop
    .endr
.Lcleanup:
    ori   $t1, $zero, 0x555
    sw    $t1, 12($t4)
    ori   $t1, $zero, 8
    sw    $t1, 16($t0)
#if HOLDOUT
    ori   $t1, $zero, 0x800
    sw    $t1, 0($t4)
#endif
    jr    $t9
    nop

    .org KERNEL + 0x170, 0
.Lfill:
    .irp offset,0,32,64,96,128,160,192,224,256,288
    cache 0x14, \offset($a1)
    .endr
    jr    $ra
    sync

    .macro action source, mask, spcmd, target, off, command
    .irp inv,0,1
    jal   .Lfill
    ori   $a3, $zero, \source
    ori   $t7, $zero, \mask
    ori   $t8, $zero, \spcmd
    addiu $v1, \target, \off
    ori   $t6, $zero, \command
    .if \inv
    cache 0x10, 96($a1)
    .else
    nop
    .endif
    sync
    jalr  $ra, $a1
    nop
    sw    $v0, 4($a0)
    addiu $a0, $a0, 4
    .endr
    .endm

    .org KERNEL + 0x270, 0
.Ldispatch:
    or    $a2, $ra, $zero
    action  1, 0x556, 16, $t4, 12, 1
    action  1, 0x555, 16, $t4, 12, 2
    action  1, 0x556, 16, $t0, 16, 8
    action  1, 0x556,  8, $t0, 16, 16
#if HOLDOUT
    action 32, 0x955,  8, $t4, 12, 0x400
    action 32, 0x555,  8, $t4, 12, 0x800
    action 32, 0x555,  8, $t4, 12, 0x400
    action 32, 0x955,  8, $t4, 12, 0x800
#else
    action  1, 0x555, 16, $t4, 12, 1
    action  1, 0x556, 16, $t4, 12, 2
    action  1, 0x556,  8, $t0, 16, 8
    action  1, 0x556, 16, $t0, 16, 16
    action  1, 0x555, 16, $t0, 16, 8
    action  1, 0x555,  8, $t0, 16, 16
#endif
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
    .rept 4 + EXTRA
    nop
    .endr
    mfc0  $t1, $13
    nop
    nop
    sw    $t6, 0($v1)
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

    trial 0x1100,  0
#if HOLDOUT
    trial 0x1240,  2
    trial 0x1380,  3
    trial 0x14c0, 10
    trial 0x1600, 11
#else
    trial 0x1240,  3
    trial 0x1380,  4
    trial 0x14c0, 10
    trial 0x1600, 12
#endif
    trial 0x1740, 16
END_KERNEL:
    nop  /* Keep end symbol distinct from the next linked routine. */
