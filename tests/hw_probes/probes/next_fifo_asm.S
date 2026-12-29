/* Nintendo SDK 5.2 header/rcp.htm lines 448, 609-658
 * https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
 * Third write while full is empirical. No assumption on interrupt latency.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_fifo
    .globl probe_fifo_end

    .macro status row
    lw    $t3, 12($t0)
    and   $t3, $t3, $t4
    sw    $t3, (4 * \row)($a0)
    .endm

    .macro irq row
    lw    $t3, 8($t1)
    andi  $t3, $t3, 4
    sw    $t3, (4 * \row)($a0)
    .endm

probe_fifo:
    lui   $t0, 0xa450
    lui   $t1, 0xa430
    lui   $t4, 0xc000
    ori   $t4, $t4, 1
    lui   $t2, 0xa02a
    ori   $t5, $zero, 336
1:  sw    $zero, 0($t2)
    addiu $t5, $t5, -1
    bne   $t5, $zero, 1b
    addiu $t2, $t2, 4
    sync
    sw    $zero, 8($t0)
    sw    $zero, 12($t0)
    status 0
    irq 1
    ori   $t3, $zero, 1519
    sw    $t3, 16($t0)
    ori   $t3, $zero, 15
    sw    $t3, 20($t0)
    ori   $t3, $zero, 1
    sw    $t3, 8($t0)
    lui   $t2, 0x002a
    sw    $t2, 0($t0)
    status 2
    ori   $t3, $zero, 256
    sw    $t3, 4($t0)
    status 3
    addiu $t2, $t2, 256
    sw    $t2, 0($t0)
    status 4
    ori   $t3, $zero, 1024
    sw    $t3, 4($t0)
    status 5
    addiu $t2, $t2, 1024
    sw    $t2, 0($t0)
    ori   $t3, $zero, 64
    sw    $t3, 4($t0)
    status 6
    sw    $zero, 12($t0)
    irq 7
    /* Distinguish the queued 1024-byte buffer from a 64-byte replacement. */
    lui   $t5, 2
4:  lw    $t3, 12($t0)
    bgez  $t3, 6f
    nop
    addiu $t5, $t5, -1
    bne   $t5, $zero, 4b
    nop
6:  and   $t3, $t3, $t4
    sw    $t3, 32($a0)
    lw    $t3, 4($t0)
    sltiu $t3, $t3, 129
    sw    $t3, 36($a0)
    irq 10
    sw    $zero, 12($t0)
    irq 11
    lui   $t5, 2
2:  lw    $t3, 12($t0)
    and   $t3, $t3, $t4
    beq   $t3, $zero, 3f
    nop
    addiu $t5, $t5, -1
    bne   $t5, $zero, 2b
    nop
3:  sw    $t3, 48($a0)
    irq 13
    sw    $zero, 12($t0)
    irq 14
    sw    $zero, 8($t0)
    status 15
    jr    $ra
    nop
probe_fifo_end:
