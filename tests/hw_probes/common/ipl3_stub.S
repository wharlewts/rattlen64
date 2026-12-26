/*
 * Clean-room open-source IPL3 stub for rattlen64 hardware probe ROMs.
 *
 * Executes at SP DMEM + 0x40 (0xA400_0040) when booted from IPL3
 * (e.g., rattlen64 `nemu64_runner` PowerOn::ipl3_8mb()).
 *
 * Copies 60 KiB (0xF000 bytes, PI_WR_LEN = 0xEFFF) from Cartridge ROM offset
 * 0x1000 (PI 0x1000_1000) into physical RDRAM at (boot_pc & 0x1FFF_FFFF) =
 * 0x0000_0400, clears PI IRQ, publishes libdragon-compatible IPL3 boot info
 * word at SP DMEM 0xA400_0008 (byte 8=device $s3, byte 9=tv $s4,
 * byte 10=reset_type $s5, byte 11=cic_seed $s6) via 32-bit aligned store,
 * and jumps to boot_pc (0x8000_0400).
 *
 * Emulator-only boot path. This does not initialize a physical console.
 * Reference: https://n64brew.dev/wiki/IPL3
 */
    .section .text
    .set noreorder
    .set noat
    .globl _ipl3_start

_ipl3_start:
    /* Configure PI Domain 1 timing from header word 0 at 0xA400_0000 */
    lui   $t0, 0xA400
    lw    $t1, 0x0000($t0)
    lui   $t2, 0xA460
    andi  $t3, $t1, 0xFF
    sw    $t3, 0x0014($t2)          /* PI_BSD_DOM1_LAT */
    srl   $t3, $t1, 8
    andi  $t3, $t3, 0xFF
    sw    $t3, 0x0018($t2)          /* PI_BSD_DOM1_PWD */
    srl   $t3, $t1, 16
    andi  $t3, $t3, 0x0F
    sw    $t3, 0x001C($t2)          /* PI_BSD_DOM1_PGS */
    srl   $t3, $t1, 20
    andi  $t3, $t3, 0x03
    sw    $t3, 0x0020($t2)          /* PI_BSD_DOM1_RLS */

    /* Clear PI DMA controller & pending PI IRQ */
    ori   $t3, $zero, 3
    sw    $t3, 0x0010($t2)          /* PI_STATUS = RESET | CLR_INTR */

    /* Read boot_pc from N64 header word at 0xA400_0008 (0x8000_0400) */
    lw    $s0, 0x0008($t0)
    lui   $t4, 0x1FFF
    ori   $t4, $t4, 0xFFFF
    and   $t5, $s0, $t4             /* phys_dest = boot_pc & 0x1FFF_FFFF */

    /* Issue PI DMA: Cart ROM 0x1000_1000 -> RDRAM phys_dest, len = 60 KiB (0xF000 B) */
    sw    $t5, 0x0000($t2)          /* PI_DRAM_ADDR */
    lui   $t6, 0x1000
    ori   $t6, $t6, 0x1000
    sw    $t6, 0x0004($t2)          /* PI_CART_ADDR */
    ori   $t7, $zero, 0xEFFF        /* PI_WR_LEN = 0xF000 - 1 (60 KiB) */
    sw    $t7, 0x000C($t2)

.Lipl3_pi_wait:
    lw    $t3, 0x0010($t2)          /* PI_STATUS */
    andi  $t3, $t3, 0x03            /* DMA_BUSY | IO_BUSY */
    bne   $t3, $zero, .Lipl3_pi_wait
    nop

    /* Clear PI IRQ */
    ori   $t3, $zero, 2
    sw    $t3, 0x0010($t2)

    /* Publish libdragon-compatible IPL3 boot info word at 0xA400_0008:
     *   byte 8  (bits 31..24) = boot device ($s3)
     *   byte 9  (bits 23..16) = tv type     ($s4)
     *   byte 10 (bits 15..8)  = reset type  ($s5: 0=cold, 1=warm)
     *   byte 11 (bits 7..0)   = cic seed    ($s6)
     * Always 32-bit aligned write (real N64 SP DMEM requires 32-bit accesses). */
    andi  $t3, $s3, 0xFF
    sll   $t3, $t3, 24
    andi  $t4, $s4, 0xFF
    sll   $t4, $t4, 16
    or    $t3, $t3, $t4
    andi  $t4, $s5, 0xFF
    sll   $t4, $t4, 8
    or    $t3, $t3, $t4
    andi  $t4, $s6, 0xFF
    or    $t3, $t3, $t4
    sw    $t3, 0x0008($t0)

    /* Jump to boot_pc (0x8000_0400) */
    jr    $s0
    nop
