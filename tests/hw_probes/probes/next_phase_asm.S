/* MI source enable, software SP interrupt and Cause.IP2 visibility.
 * Elapsed timing and CPU/RCP phase UNPINNED. Selectively invalidate
 * instruction lines and vary executed NOPs before a fixed linked SW.
 * https://n64brew.dev/wiki/Reality_Signal_Processor/Interface
 * https://n64brew.dev/wiki/MIPS_Interface
 * https://n64brew.dev/wiki/VR4300
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_phase
    .globl probe_phase_end

probe_phase:
    or    $t9, $ra, $zero
    lui   $t0, 0xa404
    lui   $t4, 0xa430
    lui   $t7, 0x5048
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

    .macro sample row
    sync
    jalr  $ra, $a1
    nop
    sw    $v0, (4 + 4 * \row)($a0)
    .endm

    .org probe_phase + 0x170, 0
.Ldispatch:
    or    $a2, $ra, $zero
    addiu $t6, $a1, 40
    .irp offset,0,32,64,96,128,160,192,224,256,288
    cache 0x10, \offset($a1)
    .endr
    sample 0
    sample 1
    cache 0x10, 64($a1)          /* SW line */
    sample 2
    cache 0x10, 96($a1)          /* SW line + 1 */
    sample 3
    cache 0x10, 128($a1)         /* SW line + 2 */
    sample 4
    cache 0x10, 64($a1)
    cache 0x10, 96($a1)
    cache 0x10, 128($a1)
    sample 5

    /* All trial lines now resident. Use the same jump at word 8,
     * moving its target within the NOP run by 0, -1, -2, 0 words. */
    addiu $t6, $a1, 48
    sample 6
    addiu $t6, $a1, 44
    sample 7
    addiu $t6, $a1, 40
    sample 8
    addiu $t6, $a1, 48
    sample 9
    jr    $a2
    addiu $a0, $a0, 40

    .macro trial addr, gap, offset
    .org probe_phase + (\addr - 0x690), 0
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
probe_phase_end:
