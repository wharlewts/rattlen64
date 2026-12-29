/* SI_DRAM_ADDR readback, no DMA or controller operations.
 * SDK 5.2 rcp.h lines 823–852 identify the address as R/W, bits 23:0.
 * https://ultra64.ca/files/documentation/online-manuals/man-v5-2/allman52/header/rcp.htm
 * Compare the linked GitHub predictions in sibits.py. Never write either
 * PIF command port. Stop immediately if SI reports busy. */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_sibits
    .globl probe_sibits_end

    .macro sample
    lw      $t0, 24($a1)
    lw      $t1, 8($a2)
    andi    $t0, $t0, 0x100b
    andi    $t1, $t1, 2
    sw      $t0, 0($a0)
    sw      $t1, 4($a0)
    addiu   $a0, $a0, 8
    andi    $t0, $t0, 3
    beq     $t0, $zero, 1f
    nop
    jr      $ra
    nop
1:
    .endm

    /* Immediate and post-SYNC readbacks of the same write. */
    .macro pair high, low
    lui     $t0, \high
    ori     $t0, $t0, \low
    sw      $t0, 0($a1)
    lw      $t1, 0($a1)
    sync
    lw      $t2, 0($a1)
    nop
    and     $t1, $t1, $a3
    and     $t2, $t2, $a3
    sw      $t1, 0($a0)
    sw      $t2, 4($a0)
    addiu   $a0, $a0, 8
    .endm

    .macro sweep high, base, reverse
    pair    0x0027, 0xa9c0
    .irp i, 0,1,2,3,4,5,6,7
    .if \reverse
    pair    \high, (\base+7-\i)
    .else
    pair    \high, (\base+\i)
    .endif
    .endr
    pair    0x0027, 0xa9c0
    sample
    .endm

probe_sibits:
    or      $v1, $a0, $zero
    addiu   $a0, $a0, 4
    lui     $a1, 0xa480
    lui     $a2, 0xa430
    lui     $a3, 0x00ff
    ori     $a3, $a3, 0xffff
    sample
    sw      $zero, 24($a1)
    sync
    sample

    sweep   0x0027, 0x5480, 0
    sweep   0x0067, 0x5480, 1
    sweep   0x0067, 0x5488, 0
    sweep   0x0027, 0x5488, 1
    sweep   0x0027, 0x5480, 1

    pair    0x0027, 0x5480
    sw      $zero, 24($a1)
    sync
    sample
    lui     $v0, 0x5349
    ori     $v0, $v0, 0x4231
    jr      $ra
    sw      $v0, 0($v1)
probe_sibits_end:
