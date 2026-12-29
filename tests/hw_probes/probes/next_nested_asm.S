/* NEC U10504EJ7V0UM00 pp.174,181,186-188,201,203,434,621-622.
 * https://datasheets.chipdb.org/NEC/Vr-Series/Vr43xx/U10504EJ7V0UMJ1.pdf
 * I_boot in 32-bit kernel mode, BEV/IE/EXL/ERL clear. Boot left Index
 * 31, EntryHi 0x80000000 and every TLB entry invalid. Use index 0 to
 * distinguish a matching invalid page from a miss. Save all three
 * exception vectors, including XTLB as a misdelivery guard.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_nested
    .globl probe_nested_end

    .macro publish off
    nop
    nop
    cache 0x19, \off($t0)
    sync
    cache 0x10, \off($t0)
    nop
    nop
    nop
    .endm

    .macro install off, tag, first, second
    lw    \first, \off($t0)
    lw    \second, (\off + 4)($t0)
    lw    $t3, \tag($t1)
    sw    $k0, \off($t0)
    sw    $t3, (\off + 4)($t0)
    publish \off
    .endm

    .macro restore off, first, second
    sw    \first, \off($t0)
    sw    \second, (\off + 4)($t0)
    publish \off
    lw    $k0, \off($t1)
    lw    $k1, (\off + 4)($t1)
    xor   $k0, $k0, \first
    xor   $k1, $k1, \second
    or    $t3, $t3, $k0
    or    $t3, $t3, $k1
    .endm

    .macro invalid vpn
    mtc0  $zero, $0
    mtc0  $zero, $2
    mtc0  $zero, $3
    lui   $t3, \vpn
    mtc0  $t3, $10
    .rept 4
    nop
    .endr
    tlbwi
    .rept 8
    nop
    .endr
    .endm

    /* kind 0/1 direct, 2/3 nested. Bit zero selects a delay slot on
     * the first fault. The nested fault uses the opposite placement. */
    .macro trial id, kind, base, offset, vec, cause
    ori   $t2, $zero, \id
    ori   $a2, $zero, \kind
    lui   $a3, \base
    ori   $a3, $a3, \offset
    ori   $t0, $zero, (\vec + 2)
    lui   $t3, ((\kind & 1) * 0x8000)
    jal   .Ltrial
    ori   $t3, $t3, \cause
    .endm

    .macro record row
    sw    $k0, (4 * \row)($a0)
    mfc0  $k1, $13
    lui   $k0, 0x8000
    ori   $k0, $k0, 0x7c
    and   $k1, $k1, $k0
    sw    $k1, (4 * \row + 4)($a0)
    mfc0  $k0, $14
    nop
    sw    $k0, (4 * \row + 8)($a0)
    bne   $k0, $a1, .Labort
    nop
    .endm

probe_nested:
    addiu $sp, $sp, -16
    sw    $ra, 0($sp)
    or    $v0, $a0, $zero
    addiu $a0, $v0, 16
    ori   $t2, $zero, 1700
    lui   $t0, 0x8000
    la    $t1, .Ljump
    lw    $k0, 0($t1)
    install 0,     4,  $t4, $t5
    install 0x80,  8,  $t6, $t7
    install 0x180, 12, $t8, $t9
    invalid 0x0060

    /* Address error, no matching TLB entry, matching odd invalid page. */
    trial 1701, 1, 0xa020, 2,    0x180, 0x10
    trial 1702, 0, 0x0040, 0x34, 0,     8
    trial 1703, 1, 0x0040, 0x34, 0,     8
    trial 1704, 1, 0x0060, 0x1040, 0x180, 8
    trial 1705, 2, 0xa020, 2,    0x180, 0x10
    trial 1706, 3, 0xa020, 2,    0x180, 0x10
    trial 1707, 2, 0x0040, 0x34, 0x180, 8
    trial 1708, 3, 0x0040, 0x34, 0x180, 8
    trial 1709, 2, 0x0060, 0x1040, 0x180, 8
    trial 1710, 3, 0x0060, 0x1040, 0x180, 8
    lui   $t2, 0x4e45
    ori   $t2, $t2, 0x5331
    b     .Lcleanup
    nop

.Labort:
    /* No retry and no jump through a guest EPC on unexpected state.
     * Keep the failing case ID and stop before issuing another fault. */
    lui   $k0, 0x3400
    mtc0  $k0, $12
    .rept 8
    nop
    .endr
.Lcleanup:
    sw    $t2, 0($v0)
    invalid 0x8000
    ori   $t3, $zero, 31
    mtc0  $t3, $0
    lui   $t0, 0x8000
    lui   $t1, 0xa000
    or    $t3, $zero, $zero
    restore 0, $t4, $t5
    restore 0x80, $t6, $t7
    restore 0x180, $t8, $t9
    sw    $t3, 4($v0)
    mfc0  $k0, $12
    mfc0  $k1, $10
    sw    $k0, 8($v0)
    sw    $k1, 12($v0)
    lw    $ra, 0($sp)
    jr    $ra
    addiu $sp, $sp, 16

.Ltrial:
    ori   $v1, $zero, 0x5abe
    or    $t1, $zero, $zero
    sltiu $k0, $a2, 2
    bne   $k0, $zero, .Ldirect
    nop
    andi  $k0, $a2, 1
    beq   $k0, $zero, .Lordinary
    nop
    la    $a1, .Louter_ds
.Louter_ds:
    b     .Labort
    syscall
.Lordinary:
    la    $a1, .Louter
.Louter:
    syscall
    b     .Labort
    nop
.Ldirect:
    beq   $a2, $zero, .Lplain
    nop
    la    $a1, .Ldirect_ds
.Ldirect_ds:
    b     .Labort
    lw    $v1, 0($a3)
.Lplain:
    la    $a1, .Lload
.Lload:
    lw    $v1, 0($a3)
    b     .Labort
    nop

.Ljump:
    j     .Lhandler
    ori   $k0, $zero, 0
    ori   $k0, $zero, 0x80
    ori   $k0, $zero, 0x180
.Lhandler:
    mfc0  $k1, $12
    nop
    andi  $k1, $k1, 7
    or    $k0, $k0, $k1             /* vector offset | Status[2:0] */
    lw    $k1, 0($a0)
    addiu $k1, $k1, 1
    sw    $k1, 0($a0)
    addiu $k1, $k1, -1
    bne   $k1, $zero, .Lrepeat
    nop
    sltiu $k1, $a2, 2
    bne   $k1, $zero, .Lfinal
    nop
    /* A second fault is allowed only after a valid first SYSCALL. */
    record 1
    srl   $k0, $t3, 31
    sll   $k0, $k0, 31
    ori   $k0, $k0, 0x20
    bne   $k1, $k0, .Labort
    nop
    lw    $k0, 4($a0)
    xori  $k0, $k0, 0x182
    bne   $k0, $zero, .Labort
    nop
    andi  $k0, $a2, 1
    bne   $k0, $zero, .Linner
    nop
    b     .Labort
    lw    $v1, 0($a3)
.Linner:
    lw    $v1, 0($a3)
    b     .Labort
    nop
.Lrepeat:
    addiu $k1, $k1, -1
    bne   $k1, $zero, .Labort       /* Third entry */
    nop
    sltiu $k1, $a2, 2
    bne   $k1, $zero, .Labort       /* Unexpected second entry */
    nop
.Lfinal:
    mfc0  $k1, $8
    nop
    sw    $k1, 28($a0)
    record 4
    bne   $k1, $t3, .Labort
    nop
    lw    $k0, 16($a0)
    bne   $k0, $t0, .Labort
    nop
    lw    $k0, 28($a0)
    bne   $k0, $a3, .Labort
    nop
    la    $k0, .Lresume
    mtc0  $k0, $14
    .rept 4
    nop
    .endr
    eret
    ori   $t1, $zero, 1             /* Must not execute */
    b     .Labort
    nop
.Lresume:
    .rept 8
    nop
    .endr
    mfc0  $k0, $12
    nop
    sw    $k0, 32($a0)
    sw    $v1, 36($a0)
    sw    $t2, 40($a0)
    sw    $t1, 44($a0)
    sync
    lui   $k1, 0x3400
    bne   $k0, $k1, .Labort
    nop
    ori   $k1, $zero, 0x5abe
    bne   $v1, $k1, .Labort
    nop
    bne   $t1, $zero, .Labort
    nop
    jr    $ra
    addiu $a0, $a0, 48
probe_nested_end:
