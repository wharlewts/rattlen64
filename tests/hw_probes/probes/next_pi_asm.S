/* Aligned 16-byte PI reads from the mkz64.py sentinel at ROM +0x10000.
 * Nintendo 64 Online Manuals v5.2, allman52/header/rcp.htm, PI register
 * definitions PI_DRAM_ADDR_REG through PI_STATUS_REG, PI_STATUS_DMA_BUSY,
 * PI_STATUS_IO_BUSY, PI_STATUS_ERROR, PI_STATUS_CLR_INTR and MI_INTR_PI.
 * allman52/n64man/os/osPiRawStartDma.htm, Description: poll for idle,
 * exclude logging and other PI users during DMA. osPiStartDma.htm,
 * Description: device and DRAM alignment and even byte count.
 * https://n64brew.dev/wiki/Peripheral_Interface
 *
 * The kernel writes only RDRAM and PI control registers. The sole DMA
 * trigger is PI_WR_LEN = 16 - 1 (cart to RDRAM). No timing assertion.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_pi
    .globl probe_pi_end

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

    /* Read bits 0..2 include ERROR, never ignore an idle error. */
    .macro status pos
    andi  $t6, $t6, 7
    sw    $t6, (\pos)($a0)
    sw    $t8, (\pos+4)($a0)
    .endm

    .macro transfer hi, seed, out, phase
    lui   $t2, \hi
    ori   $t2, $t2, 0x2040
    lui   $t3, 0xa000
    or    $t3, $t2, $t3             /* KSEG1 data and guards */

    /* 1150/55. Clear any old PI interrupt before probing. */
    ori   $t4, $zero, 2
    sw    $t4, 16($t0)
    wait_pi 0, \phase
    status \out

    /* 1151/56. Two guards, four destination words, two more guards. */
    .irp n,0,1,2,3,4,5,6,7
    ori   $t4, $zero, (\seed+\n)
    sw    $t4, (4*\n-8)($t3)
    .endr
    sync
    .irp n,0,1,2,3
    lw    $t4, (4*\n)($t3)
    sw    $t4, (\out+8+4*\n)($a0)
    .endr

    /* 1152/57. Wait for both busy bits clear and MI.PI pending. */
    sw    $t2, 0($t0)
    lui   $t4, 0x1001
    sw    $t4, 4($t0)
    ori   $t4, $zero, 15
    sw    $t4, 12($t0)
    wait_pi 16, (\phase+1)
    status (\out+24)

    /* 1153/58. Observe the complete guarded 32-byte window. */
    .irp n,0,1,2,3,4,5,6,7
    lw    $t4, (4*\n-8)($t3)
    sw    $t4, (\out+32+4*\n)($a0)
    .endr

    /* 1154/59. Acknowledge without writing PI_STATUS_RESET. */
    ori   $t4, $zero, 2
    sw    $t4, 16($t0)
    wait_pi 0, (\phase+2)
    status (\out+64)
    .endm

probe_pi:
    lui   $t0, 0xa460
    lui   $t1, 0xa430
    lui   $v0, 0x5049
    ori   $v0, $v0, 0x3031
    sw    $v0, 0($a0)
    wait_pi -1, 1
    transfer 0x0027, 0x4100, 4, 2
    transfer 0x0067, 0x6200, 76, 5
    jr    $ra
    nop
probe_pi_end:
