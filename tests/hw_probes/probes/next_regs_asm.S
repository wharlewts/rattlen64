/* Halted SP command/readback test. Emulator only, no timing observations.
 * Nintendo 5.2 online manual, header/rcp.htm rev 1.21 lines 198–264.
 * https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
 * For i=0..7 write bits 9+2i and 10+2i clear and set read bit 7+i.
 * No pair is issued with both commands enabled.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_regs
    .globl probe_regs_end

    .macro sample command
    sw      \command, 16($a1)
    sync
    lw      $t0, 16($a1)
    nop
    andi    $t0, $t0, 0x7fff
    sw      $t0, 0($a0)
    addiu   $a0, $a0, 4
    .endm

    .macro irq
    lw      $t0, 8($a2)
    nop
    andi    $t0, $t0, 1
    sw      $t0, 0($a0)
    addiu   $a0, $a0, 4
    .endm

probe_regs:
    lui     $t0, 0x5245
    ori     $t0, $t0, 0x4731
    sw      $t0, 0($a0)
    addiu   $a0, $a0, 4
    lui     $a1, 0xa404
    lui     $a2, 0xa430
    lui     $t4, 0x00aa
    ori     $t4, $t4, 0xaa00
    lui     $t5, 0x0155
    ori     $t5, $t5, 0x5400
    /* Set HALT. Clear BROKE, interrupt, step, interrupt-on-break and signals. */
    ori     $t1, $t4, 0xae
    sample  $t1
    irq
    ori     $t2, $zero, 0x200
    ori     $t3, $zero, 0x400
    ori     $t6, $zero, 8
1:
    sample  $t3
    sample  $t3
    sample  $t2
    sample  $t2
    sample  $t5
    sample  $t2
    sample  $t2
    sample  $t4
    sll     $t2, $t2, 2
    addiu   $t6, $t6, -1
    bne     $t6, $zero, 1b
    sll     $t3, $t3, 2

    /* Distinct pair commands in one write. Preserve both control fields. */
    ori     $t1, $zero, 0x140
    sample  $t1
    sample  $t5
    lui     $t1, 0x0133
    ori     $t1, $t1, 0x3200
    sample  $t1
    lui     $t1, 0x00cc
    ori     $t1, $t1, 0xcc00
    sample  $t1
    sample  $zero
    sample  $t4
    ori     $t1, $zero, 0xa0
    sample  $t1
    irq
    sync
    jr      $ra
    nop
probe_regs_end:
