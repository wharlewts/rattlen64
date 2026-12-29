/* Full SI_DRAM_ADDR register reads. SDK 5.2 rcp.h lines 823–852.
 * https://ultra64.ca/files/documentation/online-manuals/man-v5-2/allman52/header/rcp.htm
 * Use 8 MiB only. The low 24 bits always select a scratch address.
 * Upper byte patterns exercise the register alone. No SI DMA commands,
 * controller operations, or accesses through a programmed address.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_siword
    .globl probe_siword_end

    /* Read raw words immediately and after an unrelated MI read and SYNC.
     * No masking or comparison of address bits in the measurement path. */
    .macro pair high, low
    lui     $t0, \high
    ori     $t0, $t0, \low
    sw      $t0, 0($a1)
    lw      $t1, 0($a1)
    lw      $t3, 8($a2)
    sync
    lw      $t2, 0($a1)
    sw      $t1, 0($a0)
    sw      $t2, 4($a0)
    addiu   $a0, $a0, 8
    .endm

    /* Fail before any further write if busy is observed. */
    .macro idle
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

probe_siword:
    or      $v1, $a0, $zero
    addiu   $a0, $a0, 4
    lui     $a1, 0xa480
    lui     $a2, 0xa430
    idle
    sw      $zero, 24($a1)
    sync
    idle

    /* 2051 and 2052. Gray traversal and its reverse with bit 3 set. */
    pair    0x0027, 0x5480
    .irp i,0,1,3,2,6,7,5,4
    pair    0x002b, (0x32c0+\i)
    .endr
    pair    0x0027, 0x5480
    idle
    pair    0x0027, 0x5480
    .irp i,4,5,7,6,2,3,1,0
    pair    0x006b, (0x32c8+\i)
    .endr
    pair    0x0027, 0x5480
    idle

    /* 2053. Switch banks and cross a 64 KiB boundary in both directions. */
    pair    0x0027, 0x5480
    pair    0x0030, 0xfffb
    pair    0x0070, 0xffff
    pair    0x0031, 0x0001
    pair    0x0071, 0x0005
    pair    0x0031, 0x0006
    pair    0x0071, 0x0002
    pair    0x0030, 0xfffc
    pair    0x0070, 0xfff8
    pair    0x0027, 0x5480
    idle

    /* 2054 and 2055. Full high byte then walking one or zero. The final
     * zero tag gives a matched control at the identical physical address. */
    .irp hi,0xff,1,2,4,8,16,32,64,128,0
    pair    ((\hi<<8)+0x2c), 0x3ffc
    .endr
    idle
    .irp hi,0xff,0xfe,0xfd,0xfb,0xf7,0xef,0xdf,0xbf,0x7f,0
    pair    ((\hi<<8)+0x6c), 0x4000
    .endr
    idle

    /* Restore the named aligned marker from next_marker. */
    pair    0x0027, 0x5480
    sw      $zero, 24($a1)
    sync
    idle
    lui     $v0, 0x5349
    ori     $v0, $v0, 0x5731
    jr      $ra
    sw      $v0, 0($v1)
probe_siword_end:
