/* SP + DP delivery with both masks enabled. NEC VR4300 manual U10504EJ7
 * sections 6.3.5-7, 6.4.2, 6.4.18 and ERET. SDK 5.2 rcp.h SP status,
 * DPC registers, MI_INTR_MASK_REG and MI_CLR_DP_INTR.
 * https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
 * I_boot with SP halted. Use 8 bytes of uncached scratch at 0x00250000.
 * Latency UNPINNED. Read MI before each 16-NOP settling interval.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_multi
    .globl probe_multi_end

    .macro publish
    cache 0x19, 0x180($t2)
    sync
    cache 0x10, 0x180($t2)
    nop
    nop
    nop
    .endm

    .macro ack_sp
    ori   $k0, $zero, 8
    sw    $k0, 16($t1)
    .endm

    .macro ack_dp
    ori   $k0, $zero, 0x800
    sw    $k0, 0($t0)
    .endm

    .macro disarm
    ori   $k0, $zero, 0x555
    sw    $k0, 12($t0)
    ack_sp
    ack_dp
    .endm

    .macro raise_sp
    ori   $k0, $zero, 16
    sw    $k0, 16($t1)
    .endm

    .macro sample row
    lw    $k0, 8($t0)
    andi  $k0, $k0, 0x21
    sw    $k0, (4 * \row)($a0)
    .rept 16
    nop
    .endr
    mfc0  $k0, $13
    nop
    andi  $k0, $k0, 0x400
    sw    $k0, (4 * \row + 4)($a0)
    .endm

    /* Check Cause.BD, IP2, ExcCode, Status, EPC in a 129-NOP window,
     * and the pair of pending bits. Reject any synchronous exception. */
    .macro entry row, lo
    mfc0  $k1, $13
    lui   $k0, 0x8000
    ori   $k0, $k0, 0x47c
    and   $k1, $k1, $k0
    sw    $k1, (4 * \row)($a0)
    andi  $k1, $k1, 0x7c
    bne   $k1, $zero, .Labort
    nop
    mfc0  $k0, $12
    nop
    andi  $k0, $k0, 0x407
    sw    $k0, (4 * \row + 4)($a0)
    mfc0  $k0, $14
    nop
    subu  $k0, $k0, \lo
    sltiu $k0, $k0, 516
    sw    $k0, (4 * \row + 8)($a0)
    lw    $k0, 8($t0)
    andi  $k0, $k0, 0x21
    sw    $k0, (4 * \row + 12)($a0)
    .endm

    .macro resume pc
    mtc0  \pc, $14
    nop
    nop
    nop
    nop
    eret
    nop
    .endm

probe_multi:
    or    $v0, $a0, $zero
    lui   $t0, 0xa430
    lui   $t1, 0xa404
    lui   $t2, 0x4d55
    ori   $t2, $t2, 0x4c31
    sw    $t2, 0($v0)
    lui   $t2, 0x8000
    lw    $t4, 0x180($t2)
    lw    $t5, 0x184($t2)
    la    $t3, .Ljump
    lw    $t3, 0($t3)
    sw    $t3, 0x180($t2)
    sw    $zero, 0x184($t2)
    publish

    lui   $t2, 0xa025
    lui   $t3, 0xe900               /* One RDRAM SyncFull */
    sw    $t3, 0($t2)
    sw    $zero, 4($t2)
    sync
    la    $a1, .Lfirst
    la    $a2, .Lsecond
    la    $a3, .Lguard
    or    $t6, $zero, $zero
    addiu $a0, $v0, 12
.Ltrial:
    disarm
    lw    $t2, 8($t0)
    andi  $t2, $t2, 0x21
    sw    $t2, 0($a0)
    raise_sp
    lui   $t2, 0xa410
    ori   $t3, $zero, 0x15          /* Clear XBUS, FREEZE and FLUSH */
    sw    $t3, 12($t2)
    lui   $t3, 0x0025
    sw    $t3, 0($t2)
    addiu $t3, $t3, 8
    sw    $t3, 4($t2)
    ori   $t3, $zero, 4096
.Lpoll:
    lw    $t2, 8($t0)
    andi  $t2, $t2, 0x21
    xori  $t7, $t2, 0x21
    beq   $t7, $zero, .Lready
    addiu $t3, $t3, -1
    bne   $t3, $zero, .Lpoll
    nop
    addiu $t3, $t6, 1601           /* Timed out. Preserve the failed case. */
    sw    $t3, 0($v0)
    b     .Lrestore
    sw    $t2, 4($a0)
.Lready:
    sw    $t2, 4($a0)
    ori   $t2, $zero, 0x802
    sw    $t2, 12($t0)
    lw    $t2, 12($t0)
    sw    $t2, 8($a0)
    .rept 16
    nop
    .endr
    mfc0  $t2, $13
    nop
    andi  $t2, $t2, 0x400
    sw    $t2, 12($a0)
    lui   $t2, 0x3400
    ori   $t2, $t2, 0x401
    mtc0  $t2, $12
.Lfirst:
    .rept 129
    nop
    .endr
.Lsecond:
    .rept 129
    nop
    .endr
.Lguard:
    .rept 129
    nop
    .endr
.Lrecover:
    mfc0  $t2, $12
    nop
    andi  $t2, $t2, 0x407
    sw    $t2, 84($a0)
    lui   $t2, 0x3400
    mtc0  $t2, $12
    nop
    nop
    nop
    nop
    sample 22
    addiu $t6, $t6, 1
    sltiu $t2, $t6, 5
    bne   $t2, $zero, .Ltrial
    addiu $a0, $a0, 96
.Lrestore:
    disarm
    lui   $t2, 0x8000
    sw    $t4, 0x180($t2)
    sw    $t5, 0x184($t2)
    publish
    lui   $t2, 0xa000
    lw    $t3, 0x180($t2)
    xor   $t4, $t4, $t3
    lw    $t3, 0x184($t2)
    xor   $t5, $t5, $t3
    or    $t4, $t4, $t5
    sw    $t4, 4($v0)
    mfc0  $t2, $12
    nop
    jr    $ra
    sw    $t2, 8($v0)

.Ljump:
    j     .Lhandler
    nop
.Lhandler:
    lw    $k0, 16($a0)
    addiu $k0, $k0, 1
    sw    $k0, 16($a0)
    addiu $k0, $k0, -1
    bne   $k0, $zero, .Lagain
    nop
    entry 5, $a1
    xori  $k0, $t6, 1
    beq   $k0, $zero, .Ldp_first
    nop
    ack_sp
    b     .Lfirst_done
    nop
.Ldp_first:
    ack_dp
.Lfirst_done:
    sample 9
    xori  $k0, $t6, 4              /* 1605 keeps DP pending */
    beq   $k0, $zero, .Lsecond_done
    nop
    xori  $k0, $t6, 1
    beq   $k0, $zero, .Lsp_last
    nop
    ack_dp
    b     .Lsecond_done
    nop
.Lsp_last:
    ack_sp
.Lsecond_done:
    sample 11
    andi  $k0, $t6, 2              /* 1603 and 1604 reassert SP */
    beq   $k0, $zero, .Lcheck
    nop
    raise_sp
.Lcheck:
    sample 13
    xori  $k0, $t6, 2              /* 1603 clears SP again before ERET */
    bne   $k0, $zero, .Lexit
    nop
    ack_sp
.Lexit:
    sample 15
    resume $a2
.Lagain:
    addiu $k0, $k0, -1
    bne   $k0, $zero, .Labort      /* Third entry always fails */
    nop
    entry 17, $a2
    sltiu $k0, $t6, 3
    bne   $k0, $zero, .Labort      /* Unexpected second entry */
    nop
    ack_sp
    ack_dp
    lw    $k0, 8($t0)
    .rept 16
    nop
    .endr
    resume $a3
.Labort:
    lui   $k0, 0x3400
    ori   $k0, $k0, 2
    mtc0  $k0, $12
    nop
    nop
    la    $k0, .Lrecover
    resume $k0
probe_multi_end:
