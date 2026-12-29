/* Channel 0 INFO and READ. Physical discovery records the actual response.
 * https://n64brew.dev/wiki/Serial_Interface
 * https://n64brew.dev/wiki/Joybus_Protocol
 * Source PA 0x250000 and destination 0x250080, uncached throughout.
 * No assumptions about transfer duration. Timeout returns with a poisoned
 * output record and prevents any later DMA from being issued.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_si
    .globl probe_si_end

    .macro status
    lw      $t0, 24($a1)
    lw      $t1, 8($a2)
    andi    $t0, $t0, 0x100b
    andi    $t1, $t1, 2
    sw      $t0, 0($a0)
    sw      $t1, 4($a0)
    addiu   $a0, $a0, 8
    .endm

    .macro dma offset, port
    lui     $t0, 0x0025
    ori     $t0, $t0, \offset
    sw      $t0, 0($a1)
    sw      $a3, \port($a1)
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
2:  status
    sw      $zero, 24($a1)
    sync
    status
    .endm

    .macro exchange header, poison, marker
    /* Word i is 0x13570000+i except packet words and control. */
    or      $t0, $t7, $zero
    lui     $t1, 0x1357
    lui     $t2, 0xdead
    ori     $t2, $t2, 0xbeef
    ori     $t3, $zero, 16
3:  sw      $t1, 0($t0)
    sw      $t2, 128($t0)
    addiu   $t1, $t1, 1
    addiu   $t3, $t3, -1
    bne     $t3, $zero, 3b
    addiu   $t0, $t0, 4
    lui     $t0, 0xff01
    ori     $t0, $t0, \header
    lui     $t1, 0xa5a5
    ori     $t1, $t1, \poison
    lui     $t2, \marker
    ori     $t2, $t2, 2
    lui     $t3, 0x1357
    ori     $t3, $t3, 1
    sw      $t0, 0($t7)
    sw      $t1, 4($t7)
    sw      $t2, 8($t7)
    sw      $t3, 60($t7)
    ori     $t0, $zero, 0x1122
    ori     $t1, $zero, 0x3344
    sw      $t0, 124($t7)
    sw      $t1, 192($t7)
    sync
    dma     0, 16
    dma     128, 4
    addiu   $t0, $t7, 128
    ori     $t1, $zero, 16
4:  lw      $t2, 0($t0)
    addiu   $t0, $t0, 4
    sw      $t2, 0($a0)
    addiu   $t1, $t1, -1
    bne     $t1, $zero, 4b
    addiu   $a0, $a0, 4
    lw      $t0, 124($t7)
    lw      $t1, 192($t7)
    lw      $t2, 0($t7)
    lw      $t3, 4($t7)
    lw      $t4, 60($t7)
    sw      $t0, 0($a0)
    sw      $t1, 4($a0)
    sw      $t2, 8($a0)
    sw      $t3, 12($a0)
    sw      $t4, 16($a0)
    addiu   $a0, $a0, 20
    .endm

probe_si:
    lui     $t0, 0x5349
    ori     $t0, $t0, 0x3031
    sw      $t0, 0($a0)
    addiu   $a0, $a0, 4
    lui     $a1, 0xa480
    lui     $a2, 0xa430
    lui     $a3, 0x1fc0
    ori     $a3, $a3, 0x07c0
    lui     $t7, 0xa025
    sw      $zero, 24($a1)
    sync
    status
    exchange 0x0300, 0xa5fe, 0x1357
    exchange 0x0401, 0xa5a5, 0xfe57
    jr      $ra
    nop
probe_si_end:
