/* Firmware leaves Status.IE clear. Only SP is enabled in MI_INTR_MASK.
 * No Count reads, wait loops or checkpoints between measurements.
 * The gap counts executed NOP instructions. Elapsed time is UNPINNED.
 * https://n64brew.dev/wiki/Reality_Signal_Processor/Interface
 * https://n64brew.dev/wiki/MIPS_Interface
 * https://n64brew.dev/wiki/VR4300
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_ip
    .globl probe_ip_end

    .macro pending row
    lw    $t8, 8($t4)
    andi  $t8, $t8, 1
    sw    $t8, (4 * (\row))($a0)
    .endm

    .macro mask row
    lw    $t8, 12($t4)
    sw    $t8, (4 * (\row))($a0)
    .endm

    .macro cause row, gap
    .rept \gap
    nop
    .endr
    mfc0  $t8, $13
    nop
    andi  $t8, $t8, 0x400
    sw    $t8, (4 * (\row))($a0)
    .endm

    /* Every mask-clear store has I-cache offset 8. Pad between cases
     * so the two-NOP sequence retains the original linked addresses. */
    .macro trial at, row, gap
    .org probe_ip + \at, 0
    ori   $t7, $zero, 0xae          /* Halt, clear BROKE, IRQ, step, IB */
    sw    $t7, 16($t0)
    ori   $t7, $zero, 0x555         /* mask all six sources */
    sw    $t7, 12($t4)
    nop
    nop
    pending \row
    cause (\row+1), 2
    ori   $t7, $zero, 2             /* unmask SP */
    sw    $t7, 12($t4)
    mask (\row+2)

    /* For gap 2 this is next_sp 1037, including registers and offsets. */
    ori   $t7, $zero, 16
    sw    $t7, 16($t0)
    pending (\row+3)
    cause (\row+4), 2
    ori   $t7, $zero, 1
    sw    $t7, 12($t4)
    cause (\row+5), \gap
    pending (\row+6)

    mask (\row+7)
    cause (\row+8), 2
    ori   $t7, $zero, 2             /* expose the still-pending source */
    sw    $t7, 12($t4)
    cause (\row+9), 8
    ori   $t7, $zero, 8             /* acknowledge while unmasked */
    sw    $t7, 16($t0)
    pending (\row+10)
    cause (\row+11), 8
    ori   $t7, $zero, 1
    sw    $t7, 12($t4)
    mask (\row+12)
    .endm

probe_ip:
    lui   $t0, 0xa404
    lui   $t4, 0xa430
    lui   $t7, 0x4950
    ori   $t7, $t7, 0x3031
    sw    $t7, 0($a0)
    trial 0x01c,  1,  0
    trial 0x19c, 14,  1
    trial 0x31c, 27,  2
    trial 0x49c, 40,  3
    trial 0x61c, 53,  4
    trial 0x79c, 66,  8
    trial 0x91c, 79, 16
    trial 0xabc, 92, 32
    jr    $ra
    nop
probe_ip_end:
