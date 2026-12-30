/* Handwritten MIPS III driver kernel for RSP Vector Unit probe (`next_rspvu`).
 * Uploads handwritten RSP microcode into IMEM (0xA400_1000), seeds DMEM
 * (0xA400_0000), starts RSP at PC=0, waits for HALT (BREAK), and reads back
 * 124 output words from DMEM 0xA400_0400..0xA400_05EF.
 *
 * https://n64brew.dev/wiki/Reality_Signal_Processor/Interface
 * https://n64brew.dev/wiki/Reality_Signal_Processor/Vector_Unit
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_rspvu
    .globl probe_rspvu_end

probe_rspvu:
    lui     $t0, 0xA404             /* SP registers */
    lui     $t1, 0xA400             /* DMEM = 0xA400_0000, IMEM = 0xA400_1000 */
    lui     $t2, 0xA408             /* SP_PC */

    /* Preflight magic "RSPV" */
    lui     $t3, 0x5253
    ori     $t3, $t3, 0x5056
    sw      $t3, 0($a0)

    /* Halt RSP, clear BROKE, IRQ, single-step, interrupt-on-break */
    ori     $t3, $zero, 0x00AE
    sw      $t3, 16($t0)            /* SP_STATUS */

    /* Wait for SP DMA idle */
    ori     $v0, $zero, 4096
.Lwait_dma:
    lw      $v1, 24($t0)            /* SP_DMA_BUSY */
    beq     $v1, $zero, .Ldma_idle
    addiu   $v0, $v0, -1
    bne     $v0, $zero, .Lwait_dma
    nop
    ori     $t3, $zero, 1
    jr      $ra
    sw      $t3, 0($a0)

.Ldma_idle:
    /* Clear DMEM output region 0x400..0x5FF (128 words) */
    ori     $t4, $t1, 0x0400
    ori     $t5, $zero, 128
.Lclr_out:
    sw      $zero, 0($t4)
    addiu   $t4, $t4, 4
    addiu   $t5, $t5, -1
    bne     $t5, $zero, .Lclr_out
    nop

    /* Seed DMEM blocks from rspvu_dmem_seed */
    la      $t4, rspvu_dmem_seed
.Lseed_block:
    lw      $t5, 0($t4)             /* dmem byte offset or 0xFFFFFFFF */
    lw      $t6, 4($t4)             /* word count */
    addiu   $t4, $t4, 8
    beq     $t6, $zero, .Lseed_done
    nop
    or      $t7, $t1, $t5
.Lseed_word:
    lw      $t8, 0($t4)
    sw      $t8, 0($t7)
    addiu   $t4, $t4, 4
    addiu   $t7, $t7, 4
    addiu   $t6, $t6, -1
    bne     $t6, $zero, .Lseed_word
    nop
    j       .Lseed_block
    nop

.Lseed_done:
    /* Upload RSP microcode to IMEM (0xA400_1000) */
    la      $t4, rspvu_imem_count
    lw      $t6, 0($t4)
    la      $t4, rspvu_imem_words
    ori     $t7, $t1, 0x1000
.Lload_imem:
    lw      $t8, 0($t4)
    sw      $t8, 0($t7)
    addiu   $t4, $t4, 4
    addiu   $t7, $t7, 4
    addiu   $t6, $t6, -1
    bne     $t6, $zero, .Lload_imem
    nop

    /* Start RSP at PC = 0: CLEAR_HALT | CLEAR_BROKE = 0x05 */
    sw      $zero, 0($t2)           /* SP_PC = 0 */
    ori     $t3, $zero, 0x0005
    sw      $t3, 16($t0)            /* SP_STATUS */

    /* Poll SP_STATUS.HALT (bit 0) up to 65535 iterations */
    ori     $v0, $zero, 0xFFFF
.Lwait_halt:
    lw      $v1, 16($t0)
    andi    $t8, $v1, 1
    bne     $t8, $zero, .Lhalted
    addiu   $v0, $v0, -1
    bne     $v0, $zero, .Lwait_halt
    nop
    ori     $t3, $zero, 2
    jr      $ra
    sw      $t3, 0($a0)

.Lhalted:
    /* Record SP_STATUS & 0x43 (HALT | BROKE = 3) into out[1] */
    andi    $v1, $v1, 0x43
    sw      $v1, 4($a0)

    /* Read 124 result words from DMEM 0xA400_0400 into out[2..125] */
    ori     $t4, $t1, 0x0400
    addiu   $t5, $a0, 8
    ori     $t6, $zero, 124
.Lread_out:
    lw      $t8, 0($t4)
    sw      $t8, 0($t5)
    addiu   $t4, $t4, 4
    addiu   $t5, $t5, 4
    addiu   $t6, $t6, -1
    bne     $t6, $zero, .Lread_out
    nop

    jr      $ra
    nop
probe_rspvu_end:

    .include "probes/next_rspvu_ucode.inc"
