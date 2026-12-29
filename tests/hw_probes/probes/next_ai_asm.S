/* Nintendo SDK 5.2 header/rcp.htm lines 448, 609-658
 * https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
 * Two aligned silence buffers. No assumption on interrupt latency.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_ai
    .globl probe_ai_end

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

probe_ai:
    lui   $t0, 0xa450
    lui   $t1, 0xa430
    lui   $t4, 0xc000
    ori   $t4, $t4, 1
    lui   $t2, 0xa02a
    ori   $t5, $zero, 128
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
    ori   $t3, $zero, 256
    sw    $t3, 4($t0)
    status 5
    /* Remove any initial interrupt before measuring the full-to-empty path. */
    sw    $zero, 12($t0)
    irq 6
    lui   $t5, 2
2:  lw    $t3, 12($t0)
    and   $t3, $t3, $t4
    beq   $t3, $zero, 3f
    nop
    addiu $t5, $t5, -1
    bne   $t5, $zero, 2b
    nop
3:  sw    $t3, 28($a0)
    irq 8
    sw    $zero, 12($t0)
    irq 9
    sw    $zero, 8($t0)
    status 10
    jr    $ra
    nop
probe_ai_end:
