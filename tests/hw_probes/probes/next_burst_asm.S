/* PI boundary discovery, synthetic cart +0x10000 to base RDRAM only.
 * Nintendo 64 Online Manuals 5.2 allman52/header/rcp.htm PI_STATUS and
 * MI_INTR_PI, allman52/n64man/os/osPiRawStartDma.htm exclusive PI use.
 * osPiStartDma.htm specifies 8-byte DRAM alignment and even lengths.
 * Deliberately vary those conditions. The model is a prediction here.
 * https://n64brew.dev/wiki/Peripheral_Interface
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_burst
    .globl probe_burst_end
    /* At most 4096 polls. Accept immediate completion too. A timeout
     * replaces the preflight magic with the failing phase and returns.
     * expected=-1 checks idleness only before clearing a prior IRQ. */
    .macro wait_pi expected, phase
    ori   $t5, $zero, 4096
1:  lw    $t6, 16($t0)
    andi  $t7, $t6, 3
    .if \expected >= 0
    lw    $t8, 8($t1)
    andi  $t8, $t8, 16
    xori  $t9, $t8, \expected
    or    $t7, $t7, $t9
    .endif
    beq   $t7, $zero, 2f
    addiu $t5, $t5, -1
    bne   $t5, $zero, 1b
    nop
    ori   $v0, $zero, \phase
    jr    $ra
    sw    $v0, 0($a0)
2:
    .endm

    .macro status pos
    andi  $t6, $t6, 7
    or    $t6, $t6, $t8
    sw    $t6, (\pos)($a0)
    .endm

    .macro transfer trial, base, dest, source, length
    ori   $t4, $zero, 2
    sw    $t4, 16($t0)
    wait_pi 0, (2+3*\trial)
    status (4+48*\trial)

    lui   $t3, 0xa027
    ori   $t3, $t3, \base
    lui   $t4, 0xa5a5
    ori   $t4, $t4, 0xa5a5
    .irp n,-1,0,1,2,3,4,5,6,7
    sw    $t4, (4*\n)($t3)
    .endr
    sync

    lui   $t2, 0x0027
    ori   $t2, $t2, (\base+\dest)
    sw    $t2, 0($t0)
    lui   $t4, 0x1001
    ori   $t4, $t4, \source
    sw    $t4, 4($t0)
    ori   $t4, $zero, (\length-1)
    sw    $t4, 12($t0)                 /* PI_WR_LEN, cart to RAM */
    wait_pi 16, (3+3*\trial)
    status (8+48*\trial)

    .irp n,-1,0,1,2,3,4,5,6,7
    lw    $t4, (4*\n)($t3)
    sw    $t4, (16+48*\trial+4*\n)($a0)
    .endr
    ori   $t4, $zero, 2
    sw    $t4, 16($t0)
    wait_pi 0, (4+3*\trial)
    status (48+48*\trial)
    .endm

probe_burst:
    lui   $t0, 0xa460
    lui   $t1, 0xa430
    lui   $v0, 0x4252
    ori   $v0, $v0, 0x5331
    sw    $v0, 0($a0)
    wait_pi -1, 1
    transfer 0, 0x2840, 0, 0, 1
    transfer 1, 0x2840, 0, 2, 7
    transfer 2, 0x2840, 0, 4, 9
    transfer 3, 0x2840, 2, 0, 8
    transfer 4, 0x2840, 4, 0, 8
    transfer 5, 0x2840, 6, 0, 8
    transfer 6, 0x27f8, 0, 0, 16
    transfer 7, 0x27f8, 2, 0, 12
    transfer 8, 0x27f8, 4, 0, 12
    transfer 9, 0x27f8, 6, 0, 12
    jr    $ra
    nop
probe_burst_end:
