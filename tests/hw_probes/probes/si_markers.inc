/* SDK 5.2 rcp.h lines 823–852
 * https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
 * SI_DRAM_ADDR is readable [23:0]. Both PIF DMA command ports are
 * write-only. Never read those commands or use them as markers.
 * https://n64brew.dev/wiki/Joybus_Protocol
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_mark
    .globl probe_mark_end
    .globl probe_main

    .macro status
    lw      $t0, 24($a1)
    lw      $t1, 8($a2)
    andi    $t0, $t0, 0x100b
    andi    $t1, $t1, 2
    sw      $t0, 0($a0)
    sw      $t1, 4($a0)
    addiu   $a0, $a0, 8
    .endm

    .macro ack
    sw      $zero, 24($a1)
    sync
    status
    .endm

    .macro address
    lw      $t0, 0($a1)
    nop
    sll     $t0, $t0, 8
    srl     $t0, $t0, 8
    sw      $t0, 0($a0)
    addiu   $a0, $a0, 4
    .endm

    .macro mark offset
    lui     $t0, 0x0027
    ori     $t0, $t0, \offset
    sw      $t0, 0($a1)
    sync
    address
    status
    .endm

    /* A timeout leaves the rest of the records poisoned, including the
     * final marker, and returns before the next transfer can begin. */
    .macro idle
    ori     $t2, $zero, 0x4000
1:  lw      $t0, 24($a1)
    nop
    andi    $t0, $t0, 3
    beq     $t0, $zero, 2f
    addiu   $t2, $t2, -1
    bne     $t2, $zero, 1b
    nop
    jr      $ra
    nop
2:
    .endm

    .macro transfer offset, port
#if WITH_DMA
    lui     $t0, 0x0027
    ori     $t0, $t0, \offset
    sw      $t0, 0($a1)
    sw      $a3, \port($a1)
#endif
    idle
    status
    ack
    .endm

probe_mark:
    lui     $a1, 0xa480
    lui     $a2, 0xa430
    status
    address
    idle
    ack
#if WITH_DMA
    /* Channel 0 INFO. No controller READ or accessory commands. */
    lui     $a3, 0x1fc0
    ori     $a3, $a3, 0x07c0
    lui     $t7, 0xa027
    or      $t0, $t7, $zero
    lui     $t1, 0xdead
    ori     $t1, $t1, 0xbeef
    ori     $t2, $zero, 16
3:  sw      $zero, 0($t0)
    sw      $t1, 256($t0)
    addiu   $t2, $t2, -1
    bne     $t2, $zero, 3b
    addiu   $t0, $t0, 4
    lui     $t0, 0xff01
    ori     $t0, $t0, 0x0300
    lui     $t1, 0xa5a5
    ori     $t1, $t1, 0xa5fe
    ori     $t2, $zero, 1
    sw      $t0, 0($t7)
    sw      $t1, 4($t7)
    sw      $t2, 60($t7)
    ori     $t0, $zero, 0x1122
    ori     $t1, $zero, 0x3344
    sw      $t0, 252($t7)
    sw      $t1, 320($t7)
    sync
#endif
    transfer 0, 16
    transfer 256, 4
#if WITH_DMA
    lw      $t0, 256($t7)
    lw      $t1, 260($t7)
    lw      $t2, 264($t7)
    lw      $t3, 316($t7)
    lw      $t4, 252($t7)
    lw      $t5, 320($t7)
    sw      $t0, 0($a0)
    sw      $t1, 4($a0)
    sw      $t2, 8($a0)
    sw      $t3, 12($a0)
    sw      $t4, 16($a0)
    sw      $t5, 20($a0)
    addiu   $a0, $a0, 24
#endif
    /* Local readability controls. Marker writes issue no DMA. */
    mark    0x1040
    mark    0xb280
    ack
#if WITH_DMA
    mark    0xa9c0
#else
    mark    0x5480
#endif
    .rept   16
    nop
    .endr
    address
    status
    jr      $ra
    nop

    /* Sample before recorder init. The C ABI passes reset class and
     * installed RAM in a1 and a2 unchanged from common/boot.S. */
probe_main:
    lui     $t0, 0xa480
    lw      $a0, 24($t0)
    lw      $a3, 0($t0)
    andi    $a0, $a0, 0x100b
    sll     $a3, $a3, 8
    srl     $a3, $a3, 8
probe_mark_end:
    j       marker_main
    nop
