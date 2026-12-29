/* AI queue depth and interrupt controls, not a timing calibration.
 * Nintendo SDK 5.2 header/rcp.htm lines 448, 609-658.
 * https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
 * All transfers read initialized silence in PA 0x2a0000..0x2a0bff.
 * Compare queued lengths and post-drain interrupts with the warm observations.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_queue
    .globl probe_queue_end

    .macro status row
    lw    $t3, 12($t0)
    and   $t3, $t3, $t4
    sw    $t3, (4*\row)($a0)
    .endm

    .macro irq row
    lw    $t3, 8($t1)
    andi  $t3, $t3, 4
    sw    $t3, (4*\row)($a0)
    .endm

    /* Keep instruction counts identical across presence/absence controls. */
    .macro queue slot, length
    .if \length
    ori   $t3, $t2, (\slot*1024)
    sw    $t3, 0($t0)
    ori   $t3, $zero, \length
    sw    $t3, 4($t0)
    .else
    nop
    nop
    nop
    nop
    .endif
    .endm

    /* Wait at most 262144 reads. Timeout disables DMA, acknowledges
     * AI and returns the stage in the control record. */
    .macro wait mask, row, stage
    lui   $t5, 4
1:  lw    $t3, 12($t0)
    and   $t6, $t3, \mask
    beq   $t6, $zero, 2f
    addiu $t5, $t5, -1
    bne   $t5, $zero, 1b
    nop
    sw    $zero, 8($t0)
    sw    $zero, 12($t0)
    ori   $v0, $zero, \stage
    jr    $ra
    sw    $v0, 0($a0)
2:  and   $t3, $t3, $t4
    sw    $t3, (4*\row)($a0)
    .endm

    .macro trial second, third, row, stage
    ori   $t3, $zero, 1
    sw    $t3, 8($t0)
    queue 0, 256
    status \row
    irq   (\row+1)
    queue 1, \second
    status (\row+2)
    queue 2, \third
    status (\row+3)
    sw    $zero, 12($t0)
    irq   (\row+4)

    /* Capture a single length sample at FULL clear. Separate zero,
     * short (1..128) and long (>128) without pinning elapsed samples. */
    wait  $t7, (\row+5), \stage
    lw    $t3, 4($t0)
    sltiu $t6, $t3, 129
    xori  $t6, $t6, 1
    sw    $t6, (4*(\row+6))($a0)
    sltu  $t6, $zero, $t3
    sw    $t6, (4*(\row+7))($a0)
    irq   (\row+8)
    sw    $zero, 12($t0)
    irq   (\row+9)

    /* Keep any new interrupt pending across 4096 idle status reads. */
    wait  $t4, (\row+10), (\stage+1)
    irq   (\row+11)
    ori   $t5, $zero, 4096
3:  lw    $t3, 12($t0)
    addiu $t5, $t5, -1
    bne   $t5, $zero, 3b
    nop
    irq   (\row+12)
    status (\row+13)
    sw    $zero, 12($t0)
    irq   (\row+14)
    sw    $zero, 8($t0)
    status (\row+15)
    .endm

probe_queue:
    lui   $t0, 0xa450
    lui   $t1, 0xa430
    lui   $t4, 0xc000
    ori   $t4, $t4, 1
    lui   $t7, 0x8000
    ori   $t7, $t7, 1
    lui   $t2, 0xa02a
    ori   $t5, $zero, 768
1:  sw    $zero, 0($t2)
    addiu $t5, $t5, -1
    bne   $t5, $zero, 1b
    addiu $t2, $t2, 4
    sync
    lui   $t2, 0x002a
    sw    $zero, 8($t0)
    sw    $zero, 12($t0)
    wait  $t4, 1, 1
    irq   2
    ori   $t3, $zero, 1519
    sw    $t3, 16($t0)
    ori   $t3, $zero, 15
    sw    $t3, 20($t0)
    trial   0,    0,   3,  2
    trial  64,    0,  19,  4
    trial  64,   64,  35,  6
    trial  64, 1024,  51,  8
    trial 1024,   0,  67, 10
    trial 1024,  64,  83, 12
    trial 1024,1024,  99, 14
    sync
    lui   $v0, 0x5155
    ori   $v0, $v0, 0x3031
    jr    $ra
    sw    $v0, 0($a0)
probe_queue_end:
