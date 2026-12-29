/* Channel 0 INFO and READ twice. Only this kernel touches SI after the
 * physical boot stages. All DMA buffers use KSEG1. The SI_STATUS writes
 * use zero on the first pair and 8 on the second, testing whether bit 3
 * survives both forms of acknowledgement. No intentional DMA overlap.
 * Nintendo SDK 5.2 rcp.h lines 823–852
 * https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
 * https://n64brew.dev/wiki/Joybus_Protocol
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_retained
    .globl probe_retained_end
    .globl probe_main

    .macro sample
    lw      $t0, 24($a1)
    lw      $t1, 8($a2)
    andi    $t0, $t0, 0x100b
    andi    $t1, $t1, 2
    sw      $t0, 0($a0)
    sw      $t1, 4($a0)
    addiu   $a0, $a0, 8
    .endm

    .macro ack value
    ori     $t0, $zero, \value
    sw      $t0, 24($a1)
    sync
    sample
    .endm

    /* No later requests after timeout. The untouched output suffix
     * starts with 0xdeadbeef, which is outside the status mask. */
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

    .macro dma offset, port, value
    lui     $t0, 0x0025
    ori     $t0, $t0, \offset
    sw      $t0, 0($a1)
    sw      $a3, \port($a1)
    idle
    sample
    ack     \value
    .endm

    .macro exchange header, poison, terminator, value
    or      $t0, $t7, $zero
    lui     $t1, 0xdead
    ori     $t1, $t1, 0xbeef
    ori     $t2, $zero, 16
3:  sw      $zero, 0($t0)
    sw      $t1, 128($t0)
    addiu   $t2, $t2, -1
    bne     $t2, $zero, 3b
    addiu   $t0, $t0, 4
    lui     $t0, 0xff01
    ori     $t0, $t0, \header
    lui     $t1, 0xa5a5
    ori     $t1, $t1, \poison
    lui     $t2, \terminator
    ori     $t3, $zero, 1
    sw      $t0, 0($t7)
    sw      $t1, 4($t7)
    sw      $t2, 8($t7)
    sw      $t3, 60($t7)
    ori     $t0, $zero, 0x1122
    ori     $t1, $zero, 0x3344
    sw      $t0, 124($t7)
    sw      $t1, 192($t7)
    sync
    dma     0, 16, \value
    dma     128, 4, \value
    /* Four reply words, including the control byte, then both guards. */
    lw      $t0, 128($t7)
    lw      $t1, 132($t7)
    lw      $t2, 136($t7)
    lw      $t3, 188($t7)
    lw      $t4, 124($t7)
    lw      $t5, 192($t7)
    sw      $t0, 0($a0)
    sw      $t1, 4($a0)
    sw      $t2, 8($a0)
    sw      $t3, 12($a0)
    sw      $t4, 16($a0)
    sw      $t5, 20($a0)
    addiu   $a0, $a0, 24
    .endm

probe_retained:
    lui     $a1, 0xa480
    lui     $a2, 0xa430
    lui     $a3, 0x1fc0
    ori     $a3, $a3, 0x07c0
    lui     $t7, 0xa025
    sample
    idle
    ack     0
    ack     8
    exchange 0x0300, 0xa5fe, 0, 0
    exchange 0x0401, 0xa5a5, 0xfe00, 0
    exchange 0x0300, 0xa5fe, 0, 8
    exchange 0x0401, 0xa5a5, 0xfe00, 8
    ack     8
    ack     0
    jr      $ra
    nop

    /* Earliest sample after common/boot.S, before C, recorder, ACK or DMA.
     * Keep reset class in a1 and RAM size in a2 for the C driver. */
probe_main:
    lui     $a0, 0xa480
    lw      $a0, 24($a0)
    lui     $a3, 0xa430
    lw      $a3, 8($a3)
    andi    $a0, $a0, 0x100b
    andi    $a3, $a3, 2
probe_retained_end:
    j       retained_main
    nop
