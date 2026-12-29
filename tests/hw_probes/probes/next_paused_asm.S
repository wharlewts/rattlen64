/* Submit while disabled with zero, one or two priming transfers.
 * SDK 5.2 rcp.h lines 609-658 define the register fields, but not the
 * outcome of an effectively zero submission at each occupancy.
 * https://ultra64.ca/files/documentation/online-manuals/man-v5-2/allman52/header/rcp.htm
 * Readback and promotion timing are hypotheses. Timing UNPINNED.
 * Disable only when idle. On timeout leave CONTROL untouched. All sample storage is quiet
 * including room for a maximum transfer after each candidate address.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_paused
    .globl probe_paused_end

    /* Keep the first status read that met the predicate in t3.
     * Abort at 1,048,576 polls and retain the ordinal of the wait. */
    .macro wait mask
    addiu $t9, $t9, 1
    lui   $t5, 16
1:  lw    $t3, 12($t0)
    and   $t6, $t3, \mask
    beq   $t6, $zero, 2f
    addiu $t5, $t5, -1
    bne   $t5, $zero, 1b
    nop
    b     .Lstop
    nop
2:
    .endm

    /* Pack status bits 31, 30 and 0, the MI.AI bit and LEN
     * shifted left three. The final row adds MI.AI after acknowledgement
     * in bit 1. Each register is a separate uncached read. */
    .macro snapshot offset
    lw    $t5, 4($t0)
    lw    $t6, 8($t1)
    and   $t3, $t3, $t4
    andi  $t6, $t6, 4
    or    $t3, $t3, $t6
    sll   $t5, $t5, 3
    or    $t3, $t3, $t5
    .if \offset == 20
    sw    $zero, 12($t0)
    lw    $t6, 8($t1)
    andi  $t6, $t6, 4
    srl   $t6, $t6, 1
    or    $t3, $t3, $t6
    .endif
    sw    $t3, \offset($a0)
    .endm

probe_paused:
    or    $v0, $a0, $zero
    lui   $t0, 0xa450
    lui   $t1, 0xa430
    lui   $t4, 0xc000
    ori   $t4, $t4, 1
    lui   $t7, 0x8000
    ori   $t7, $t7, 1
    or    $t9, $zero, $zero
    wait  $t4
    sw    $zero, 8($t0)
    sw    $zero, 12($t0)
    and   $t3, $t3, $t4
    sw    $t3, 4($v0)
    lw    $t3, 8($t1)
    andi  $t3, $t3, 4
    sw    $t3, 8($v0)

    /* PA 0x2a0000..0x2e0fff, three addresses 0x400 bytes apart. */
    lui   $t2, 0xa02a
    lui   $t5, 1
    ori   $t5, $t5, 1024
1:  sw    $zero, 0($t2)
    addiu $t5, $t5, -1
    bne   $t5, $zero, 1b
    addiu $t2, $t2, 4
    sync
    lui   $t2, 0x002a
    ori   $t3, $zero, 1519
    sw    $t3, 16($t0)
    ori   $t3, $zero, 15
    sw    $t3, 20($t0)
    addiu $a0, $v0, 16
    or    $a1, $zero, $zero
.Lpanel:
    or    $a2, $zero, $zero
.Ltrial:
    beq   $a1, $zero, .Lready
    ori   $t3, $zero, 256
    sw    $t2, 0($t0)
    sw    $t3, 4($t0)
    xori  $t6, $a1, 1
    beq   $t6, $zero, .Lready
    ori   $t6, $t2, 0x400
    sw    $t6, 0($t0)
    sw    $t3, 4($t0)
.Lready:
    /* Observe priming IRQ and clear it to isolate the candidate. */
    lw    $t3, 12($t0)
    snapshot 0
    sw    $zero, 12($t0)
    or    $a3, $a2, $zero
    sltiu $t6, $a2, 2
    bne   $t6, $zero, .Lsubmit
    xori  $t6, $a2, 2
    beq   $t6, $zero, .Lsubmit
    ori   $a3, $zero, 7
    xori  $t6, $a2, 3
    beq   $t6, $zero, .Lsubmit
    ori   $a3, $zero, 8
    xori  $t6, $a2, 4
    beq   $t6, $zero, .Lsubmit
    ori   $a3, $zero, 16
    ori   $a3, $zero, 64
.Lsubmit:
    ori   $t3, $t2, 0x800
    sw    $t3, 0($t0)
    sw    $a3, 4($t0)
    lw    $t3, 12($t0)
    snapshot 4
    /* Wait with DMA disabled, preserving any start IRQ. */
    ori   $t5, $zero, 8192
1:  addiu $t5, $t5, -1
    bne   $t5, $zero, 1b
    nop
    lw    $t3, 12($t0)
    snapshot 8
    sw    $zero, 12($t0)
    ori   $t3, $zero, 1
    sw    $t3, 8($t0)
    lw    $t3, 12($t0)
    snapshot 12
    sw    $zero, 12($t0)
    wait  $t7
    snapshot 16
    sw    $zero, 12($t0)
    wait  $t4
    snapshot 20
    sw    $zero, 8($t0)
    addiu $a2, $a2, 1
    sltiu $t3, $a2, 6
    bne   $t3, $zero, .Ltrial
    addiu $a0, $a0, 24
    addiu $a1, $a1, 1
    sltiu $t3, $a1, 3
    bne   $t3, $zero, .Lpanel
    nop
    lui   $t9, 0x5041
    ori   $t9, $t9, 0x5531
.Lstop:
    sw    $zero, 12($t0)
    lw    $t3, 12($t0)
    and   $t3, $t3, $t4
    sw    $t3, 12($v0)
    jr    $ra
    sw    $t9, 0($v0)
probe_paused_end:
