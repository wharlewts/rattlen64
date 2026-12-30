/*
 * Handwritten MIPS III silicon tie-breaker probe kernel
 * (`next_tiebreak8`, Preflight 5299, Case IDs 5200-5204, 57 words total).
 *
 *   - 5299 ( 1): Preflight magic "TB08" (0x54423038)
 *   - 5200 (12): AI 0x2000 boundary carry silicon bug & AI_BITRATE=0 ABUS stop
 *   - 5201 (10): DPC_SET_FLUSH & DPC_CLR_XBUS_DMEM_DMA safe status drain (zero RDP-wedging)
 *   - 5202 (12): VI_V_SYNC=0/1 VI_CURRENT freeze & SERRATE field parity (clean VI save/restore)
 *   - 5203 (14): COP0/ERET 0..4 NOP hazard sweeps (Status.IE=0, EntryHi->TLBP, MI_INTR_MASK->ERET)
 *   - 5204 ( 8): PIF_RAM[0x3F] (0xBFC007FC) post-IPL2 / post-boot status byte
 *
 * Hardware-safe for physical N64 execution via SummerCart64 (`rom-write on`, `--controllers none`).
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_tiebreak8

    .macro save32 reg
    sw      \reg, 0($a0)
    addiu   $a0, $a0, 4
    .endm

    .macro load32 reg, val
    lui     \reg, ((\val >> 16) & 0xffff)
    ori     \reg, \reg, (\val & 0xffff)
    .endm

    .macro diag_arm rec_lbl
    sw      $zero, 0x00($s7)        /* exc_count = 0 */
    ori     $t8, $zero, 4
    sw      $t8, 0x04($s7)          /* max_exc = 4 */
    la      $t8, \rec_lbl
    sw      $t8, 0x08($s7)          /* recovery_pc */
    sw      $zero, 0x0C($s7)        /* first_cause */
    sw      $zero, 0x10($s7)        /* first_epc */
    sw      $zero, 0x14($s7)        /* first_status */
    sw      $zero, 0x34($s7)        /* overflowed */
    .endm

    .macro diag_disarm
    sw      $zero, 0x08($s7)
    .endm

probe_tiebreak8:
    addiu   $sp, $sp, -96
    sw      $ra, 92($sp)
    sw      $s0, 88($sp)
    sw      $s1, 84($sp)
    sw      $s2, 80($sp)
    sw      $s3, 76($sp)
    sw      $s4, 72($sp)
    sw      $s5, 68($sp)
    sw      $s6, 64($sp)
    sw      $s7, 60($sp)

    /* Save $s7 = ExcDiag (0xA03F_E800) */
    load32  $s7, 0xA03FE800

    /* Snapshot PIF_RAM[0x3F] / boot state BEFORE touching any hardware!
     * Store in $s0..$s4 for case 5204. */
    load32  $t0, 0xBFC007C0
    lw      $s0, 0x3C($t0)          /* 0xBFC007FC word */
    lbu     $s1, 0x3F($t0)          /* 0xBFC007FF byte */
    lw      $s2, 0x38($t0)          /* 0xBFC007F8 word */
    lw      $s3, 0x00($t0)          /* 0xBFC007C0 word */
    load32  $t1, 0xA4800018
    lw      $s4, 0x00($t1)          /* SI_STATUS at entry */

    /* =====================================================================
     * 5299 (1): Preflight magic "TB08"
     * ===================================================================== */
    load32  $t0, 0x54423038
    save32  $t0

    /* =====================================================================
     * 5200 (12): AI 0x2000 boundary carry & AI_BITRATE=0 ABUS stop
     * ===================================================================== */
    /* Zero scratch audio buffer at 0xA028_1F80..0xA028_4080 (small chunks) */
    load32  $t0, 0xA0281FC0
    ori     $t1, $zero, 32
.L5200_z1:
    sw      $zero, 0($t0)
    addiu   $t0, $t0, 4
    addiu   $t1, $t1, -1
    bne     $t1, $zero, .L5200_z1
    nop

    load32  $t0, 0xA4500000         /* AI base */
    sw      $zero, 0x08($t0)        /* AI_CONTROL = 0 */
    sw      $zero, 0x0C($t0)        /* clear AI_STATUS */
    ori     $t1, $zero, 0x0100      /* fast safe DACRATE */
    sw      $t1, 0x10($t0)          /* AI_DACRATE */
    ori     $t1, $zero, 0x000F
    sw      $t1, 0x14($t0)          /* AI_BITRATE = 15 */
    ori     $t1, $zero, 1
    sw      $t1, 0x08($t0)          /* AI_CONTROL = 1 (DMA enable) */

    /* Test A: (0x0028_1FC0 + 0x40) & 0x1FFF == 0 boundary carry */
    load32  $t2, 0x00281FC0
    sw      $t2, 0x00($t0)          /* AI_DRAM_ADDR */
    ori     $t3, $zero, 0x0040
    sw      $t3, 0x04($t0)          /* AI_LEN = 0x40 */
    lw      $t4, 0x0C($t0)          /* [0] AI_STATUS after DMA1 */
    save32  $t4
    lw      $t4, 0x04($t0)          /* [1] AI_LEN after DMA1 */
    save32  $t4

    load32  $t2, 0x00282000
    sw      $t2, 0x00($t0)          /* AI_DRAM_ADDR DMA2 */
    ori     $t3, $zero, 0x0040
    sw      $t3, 0x04($t0)          /* AI_LEN = 0x40 */
    lw      $t4, 0x0C($t0)          /* [2] AI_STATUS after DMA2 (expect FULL|BUSY) */
    save32  $t4
    lw      $t4, 0x04($t0)          /* [3] AI_LEN after DMA2 */
    save32  $t4

    /* Bounded wait for FULL bit (bit 31) to clear */
    load32  $t5, 50000
.L5200_w1:
    lw      $t4, 0x0C($t0)
    bgez    $t4, .L5200_w1_done
    addiu   $t5, $t5, -1
    bne     $t5, $zero, .L5200_w1
    nop
.L5200_w1_done:
    lw      $t4, 0x0C($t0)          /* [4] AI_STATUS after DMA1 drains */
    save32  $t4
    lw      $t4, 0x04($t0)          /* [5] AI_LEN after DMA1 drains */
    save32  $t4

    /* Bounded wait for BUSY bit (bit 30) to clear */
    load32  $t5, 50000
.L5200_w2:
    lw      $t4, 0x0C($t0)
    lui     $t6, 0x4000
    and     $t6, $t4, $t6
    beq     $t6, $zero, .L5200_w2_done
    addiu   $t5, $t5, -1
    bne     $t5, $zero, .L5200_w2
    nop
.L5200_w2_done:
    lw      $t4, 0x0C($t0)          /* [6] AI_STATUS after DMA2 drains */
    save32  $t4
    lw      $t4, 0x04($t0)          /* [7] AI_LEN after DMA2 drains */
    save32  $t4

    /* Test B: AI_BITRATE = 0 ABUS stop */
    sw      $zero, 0x0C($t0)        /* clear AI intr */
    sw      $zero, 0x14($t0)        /* AI_BITRATE = 0 */
    load32  $t2, 0x00282000
    sw      $t2, 0x00($t0)
    ori     $t3, $zero, 0x0040
    sw      $t3, 0x04($t0)          /* queue 64B with BITRATE=0 */
    /* Fixed delay 2048 loop iters */
    ori     $t5, $zero, 2048
.L5200_d1:
    addiu   $t5, $t5, -1
    bne     $t5, $zero, .L5200_d1
    nop
    lw      $t4, 0x0C($t0)          /* [8] AI_STATUS with BITRATE=0 */
    save32  $t4
    lw      $t4, 0x04($t0)          /* [9] AI_LEN with BITRATE=0 */
    save32  $t4

    /* Restore BITRATE = 15 and wait bounded */
    ori     $t1, $zero, 0x000F
    sw      $t1, 0x14($t0)
    load32  $t5, 50000
.L5200_w3:
    lw      $t4, 0x0C($t0)
    lui     $t6, 0x4000
    and     $t6, $t4, $t6
    beq     $t6, $zero, .L5200_w3_done
    addiu   $t5, $t5, -1
    bne     $t5, $zero, .L5200_w3
    nop
.L5200_w3_done:
    lw      $t4, 0x0C($t0)          /* [10] AI_STATUS after BITRATE=15 drain */
    save32  $t4
    lw      $t4, 0x04($t0)          /* [11] AI_LEN after BITRATE=15 drain */
    save32  $t4

    /* Cleanly disable AI */
    sw      $zero, 0x08($t0)        /* AI_CONTROL = 0 */
    sw      $zero, 0x0C($t0)        /* clear AI_STATUS */

    /* =====================================================================
     * 5201 (10): DPC_SET_FLUSH & DPC_CLR_XBUS_DMEM_DMA safe status drain
     * Zero RDP commands issued; status-register only.
     * ===================================================================== */
    load32  $t0, 0xA4100000         /* DPC base */
    /* Clear XBUS, FREEZE, FLUSH first to normalize */
    ori     $t1, $zero, 0x0015      /* CLR_XBUS(1) | CLR_FREEZE(4) | CLR_FLUSH(16) */
    sw      $t1, 0x0C($t0)
    nop
    nop
    lw      $t4, 0x0C($t0)          /* [0] DPC_STATUS baseline */
    save32  $t4

    /* SET_FLUSH (bit 5 = 0x20) */
    ori     $t1, $zero, 0x0020
    sw      $t1, 0x0C($t0)
    lw      $t4, 0x0C($t0)          /* [1] DPC_STATUS right after SET_FLUSH */
    save32  $t4
    ori     $t5, $zero, 64
.L5201_d1:
    addiu   $t5, $t5, -1
    bne     $t5, $zero, .L5201_d1
    nop
    lw      $t4, 0x0C($t0)          /* [2] DPC_STATUS after 64 iters */
    save32  $t4

    /* CLR_FLUSH (bit 4 = 0x10) */
    ori     $t1, $zero, 0x0010
    sw      $t1, 0x0C($t0)
    lw      $t4, 0x0C($t0)          /* [3] DPC_STATUS after CLR_FLUSH */
    save32  $t4

    /* SET_XBUS_DMEM_DMA (bit 1 = 0x02) then CLR_XBUS_DMEM_DMA (bit 0 = 0x01) */
    ori     $t1, $zero, 0x0002
    sw      $t1, 0x0C($t0)
    lw      $t4, 0x0C($t0)          /* [4] DPC_STATUS after SET_XBUS */
    save32  $t4
    ori     $t1, $zero, 0x0001
    sw      $t1, 0x0C($t0)
    lw      $t4, 0x0C($t0)          /* [5] DPC_STATUS after CLR_XBUS */
    save32  $t4

    /* SET_FREEZE (bit 3 = 0x08) then CLR_FREEZE (bit 2 = 0x04) */
    ori     $t1, $zero, 0x0008
    sw      $t1, 0x0C($t0)
    lw      $t4, 0x0C($t0)          /* [6] DPC_STATUS after SET_FREEZE */
    save32  $t4
    ori     $t1, $zero, 0x0004
    sw      $t1, 0x0C($t0)
    lw      $t4, 0x0C($t0)          /* [7] DPC_STATUS after CLR_FREEZE */
    save32  $t4

    /* Clear counters (0x03C0) and read DPC_STATUS + DPC_BUFBUSY */
    ori     $t1, $zero, 0x03C0
    sw      $t1, 0x0C($t0)
    lw      $t4, 0x0C($t0)          /* [8] DPC_STATUS after CLR counters */
    save32  $t4
    lw      $t4, 0x14($t0)          /* [9] DPC_BUFBUSY */
    save32  $t4

    /* =====================================================================
     * 5202 (12): VI_V_SYNC=0/1 VI_CURRENT freeze & SERRATE field parity
     * Save all VI regs first, force deterministic VI state, restore at end!
     * ===================================================================== */
    load32  $t0, 0xA4400000         /* VI base */
    lw      $t1, 0x00($t0); sw $t1,  0($sp) /* VI_CTRL */
    lw      $t1, 0x04($t0); sw $t1,  4($sp) /* VI_ORIGIN */
    lw      $t1, 0x08($t0); sw $t1,  8($sp) /* VI_WIDTH */
    lw      $t1, 0x0C($t0); sw $t1, 12($sp) /* VI_V_INTR */
    lw      $t1, 0x14($t0); sw $t1, 16($sp) /* VI_BURST */
    lw      $t1, 0x18($t0); sw $t1, 20($sp) /* VI_V_SYNC */
    lw      $t1, 0x1C($t0); sw $t1, 24($sp) /* VI_H_SYNC */
    lw      $t1, 0x20($t0); sw $t1, 28($sp) /* VI_LEAP */
    lw      $t1, 0x24($t0); sw $t1, 32($sp) /* VI_H_START */
    lw      $t1, 0x28($t0); sw $t1, 36($sp) /* VI_V_START */
    lw      $t1, 0x2C($t0); sw $t1, 40($sp) /* VI_V_BURST */
    lw      $t1, 0x30($t0); sw $t1, 44($sp) /* VI_X_SCALE */
    lw      $t1, 0x34($t0); sw $t1, 48($sp) /* VI_Y_SCALE */

    /* Deterministic VI init (identical between normal and silent builds!) */
    ori     $t1, $zero, 0x0002      /* 16-bit, SERRATE=0 */
    sw      $t1, 0x00($t0)          /* VI_CTRL */
    load32  $t1, 0x00100000
    sw      $t1, 0x04($t0)          /* VI_ORIGIN */
    ori     $t1, $zero, 320
    sw      $t1, 0x08($t0)          /* VI_WIDTH */
    ori     $t1, $zero, 0x0200
    sw      $t1, 0x0C($t0)          /* VI_V_INTR */
    sw      $zero, 0x10($t0)        /* clear VI_CURRENT / VI intr */
    ori     $t1, $zero, 0x0C15
    sw      $t1, 0x1C($t0)          /* VI_H_SYNC */

    /* Test A: VI_V_SYNC = 0 (settle 2000 iters before sampling v0!) */
    sw      $zero, 0x18($t0)        /* VI_V_SYNC = 0 */
    lw      $t4, 0x18($t0)          /* [0] VI_V_SYNC readback (0) */
    save32  $t4
    lw      $t4, 0x1C($t0)          /* [1] VI_H_SYNC readback (0xC15) */
    save32  $t4
    ori     $t5, $zero, 2000
.L5202_s0:
    addiu   $t5, $t5, -1
    bne     $t5, $zero, .L5202_s0
    nop
    lw      $t6, 0x10($t0)          /* v0 = settled VI_CURRENT (V_SYNC=0) */
    ori     $t5, $zero, 4000
.L5202_d0:
    addiu   $t5, $t5, -1
    bne     $t5, $zero, .L5202_d0
    nop
    lw      $t7, 0x10($t0)          /* v1 = VI_CURRENT after 4000 iters */
    subu    $t4, $t7, $t6
    sltu    $t4, $zero, $t4         /* [2] (v1 != v0) -> 0=frozen, 1=advancing */
    save32  $t4

    /* Test B: VI_V_SYNC = 1 (settle 2000 iters before sampling v0!) */
    ori     $t1, $zero, 1
    sw      $t1, 0x18($t0)          /* VI_V_SYNC = 1 */
    lw      $t4, 0x18($t0)          /* [3] VI_V_SYNC readback (1) */
    save32  $t4
    lw      $t4, 0x0C($t0)          /* [4] VI_V_INTR readback (0x200) */
    save32  $t4
    ori     $t5, $zero, 2000
.L5202_s1:
    addiu   $t5, $t5, -1
    bne     $t5, $zero, .L5202_s1
    nop
    lw      $t6, 0x10($t0)          /* v0 = settled VI_CURRENT (V_SYNC=1) */
    ori     $t5, $zero, 4000
.L5202_d1:
    addiu   $t5, $t5, -1
    bne     $t5, $zero, .L5202_d1
    nop
    lw      $t7, 0x10($t0)          /* v1 = VI_CURRENT after 4000 iters */
    subu    $t4, $t7, $t6
    sltu    $t4, $zero, $t4         /* [5] (v1 != v0) -> 0=frozen, 1=advancing */
    save32  $t4

    /* Test C: VI_V_SYNC = 2 (poll up to 8000 iters for any change from v0) */
    ori     $t1, $zero, 2
    sw      $t1, 0x18($t0)          /* VI_V_SYNC = 2 */
    ori     $t5, $zero, 2000
.L5202_s2:
    addiu   $t5, $t5, -1
    bne     $t5, $zero, .L5202_s2
    nop
    lw      $t6, 0x10($t0)
    ori     $t4, $zero, 0
    ori     $t5, $zero, 8000
.L5202_d2:
    lw      $t7, 0x10($t0)
    bne     $t7, $t6, .L5202_d2_chg
    addiu   $t5, $t5, -1
    bne     $t5, $zero, .L5202_d2
    nop
    j       .L5202_d2_done
    nop
.L5202_d2_chg:
    ori     $t4, $zero, 1
.L5202_d2_done:
    save32  $t4                     /* [6] V_SYNC=2 ever changed (0=frozen, 1=advancing) */

    /* Test D: SERRATE=0 vs SERRATE=1 field parity toggle (V_SYNC=10, fast wrap) */
    ori     $t1, $zero, 0x000A      /* 10 half-lines */
    sw      $t1, 0x18($t0)
    ori     $t1, $zero, 0x0002      /* SERRATE=0 */
    sw      $t1, 0x00($t0)
    lw      $t6, 0x10($t0)
    andi    $t6, $t6, 1
    ori     $t4, $zero, 0
    ori     $t5, $zero, 60000
.L5202_ser0:
    lw      $t7, 0x10($t0)
    andi    $t7, $t7, 1
    bne     $t7, $t6, .L5202_ser0_chg
    addiu   $t5, $t5, -1
    bne     $t5, $zero, .L5202_ser0
    nop
    j       .L5202_ser0_done
    nop
.L5202_ser0_chg:
    ori     $t4, $zero, 1
.L5202_ser0_done:
    save32  $t4                     /* [7] SERRATE=0 field bit ever toggled */

    ori     $t1, $zero, 0x0042      /* SERRATE=1 (bit 6) */
    sw      $t1, 0x00($t0)
    ori     $t1, $zero, 0x000A
    sw      $t1, 0x18($t0)
    lw      $t4, 0x00($t0)          /* [8] VI_CTRL readback with SERRATE=1 */
    save32  $t4
    lw      $t6, 0x10($t0)
    andi    $t6, $t6, 1
    ori     $t4, $zero, 0
    ori     $t5, $zero, 60000
.L5202_ser1:
    lw      $t7, 0x10($t0)
    andi    $t7, $t7, 1
    bne     $t7, $t6, .L5202_ser1_chg
    addiu   $t5, $t5, -1
    bne     $t5, $zero, .L5202_ser1
    nop
    j       .L5202_ser1_done
    nop
.L5202_ser1_chg:
    ori     $t4, $zero, 1
.L5202_ser1_done:
    save32  $t4                     /* [9] SERRATE=1 field bit ever toggled */

    /* Test E: VI_CURRENT write clears MI_INTR_VI (bit 3) */
    load32  $t2, 0xA4300008         /* MI_INTR */
    sw      $zero, 0x10($t0)        /* write VI_CURRENT to clear VI intr */
    lw      $t4, 0x00($t2)
    andi    $t4, $t4, 0x0008        /* [10] MI_INTR & VI after clear */
    save32  $t4
    lw      $t4, 0x18($t0)          /* [11] VI_V_SYNC readback (0x20C) */
    save32  $t4

    /* Cleanly restore all VI registers */
    lw      $t1, 48($sp); sw $t1, 0x34($t0)
    lw      $t1, 44($sp); sw $t1, 0x30($t0)
    lw      $t1, 40($sp); sw $t1, 0x2C($t0)
    lw      $t1, 36($sp); sw $t1, 0x28($t0)
    lw      $t1, 32($sp); sw $t1, 0x24($t0)
    lw      $t1, 28($sp); sw $t1, 0x20($t0)
    lw      $t1, 24($sp); sw $t1, 0x1C($t0)
    lw      $t1, 20($sp); sw $t1, 0x18($t0)
    lw      $t1, 16($sp); sw $t1, 0x14($t0)
    lw      $t1, 12($sp); sw $t1, 0x0C($t0)
    lw      $t1,  8($sp); sw $t1, 0x08($t0)
    lw      $t1,  4($sp); sw $t1, 0x04($t0)
    lw      $t1,  0($sp); sw $t1, 0x00($t0)
    sw      $zero, 0x10($t0)        /* clear any VI intr */

    /* =====================================================================
     * 5203 (14): COP0/ERET 0..4 NOP hazard sweeps
     *   [0..3]  MTC0 Status.IE=0 with pending SW0 (0..3 NOPs)
     *   [4..8]  MTC0 EntryHi -> TLBP (0..4 NOPs)
     *   [9..13] SW MI_INTR_MASK -> ERET (0..4 NOPs)
     * ===================================================================== */
    mfc0    $s5, $12                /* save Status */
    load32  $t0, 0xA430000C
    lw      $s6, 0x00($t0)          /* save MI_INTR_MASK */

    /* --- 5203A: MTC0 Status(IE=0) with pending Cause.IP0 (0..3 NOPs) --- */
    .macro test_ie0_hazard nops, rec_lbl, base_lbl
    /* Clear IE, set EXL=1, IM0=1, IE=1 in Status, set Cause.IP0=1, ERET to base_lbl */
    mfc0    $t0, $12
    load32  $t1, 0xFFFF00FE
    and     $t0, $t0, $t1
    ori     $t0, $t0, 0x0103        /* IM0 | EXL | IE */
    mtc0    $t0, $12
    nop; nop; nop; nop
    ori     $t1, $zero, 0x0100      /* Cause.IP0 = 1 */
    mtc0    $t1, $13
    nop; nop; nop; nop
    diag_arm \rec_lbl
    la      $t2, \base_lbl
    mtc0    $t2, $14                /* EPC = base_lbl */
    nop; nop; nop; nop
    /* Prepare Status with IE=0 (EXL=0, IM0=1) in $t3 */
    mfc0    $t3, $12
    load32  $t1, 0xFFFFFFFC
    and     $t3, $t3, $t1           /* EXL=0, IE=0 */
    eret
    nop
\base_lbl:
    mtc0    $t3, $12                /* disable IE */
    .rept \nops
    nop
    .endr
    nop
    nop
    nop
    nop
\rec_lbl:
    diag_disarm
    mtc0    $zero, $13              /* clear Cause.IP0 */
    nop; nop; nop
    lw      $t4, 0x00($s7)          /* exc_count (0 = masked, 1 = fired) */
    sll     $t4, $t4, 16
    lw      $t5, 0x10($s7)          /* first_epc */
    beq     $t5, $zero, 1f
    nop
    la      $t6, \base_lbl
    subu    $t5, $t5, $t6
    andi    $t5, $t5, 0xFFFF
    or      $t4, $t4, $t5
1:
    save32  $t4
    .endm

    test_ie0_hazard 0, .L5203a_r0, .L5203a_b0
    test_ie0_hazard 1, .L5203a_r1, .L5203a_b1
    test_ie0_hazard 2, .L5203a_r2, .L5203a_b2
    test_ie0_hazard 3, .L5203a_r3, .L5203a_b3

    /* --- 5203B: MTC0 EntryHi -> TLBP (0..4 NOPs) --- */
    /* Install TLB entry 0 at VPN2=0x0000_2000 (ASID=0) */
    mtc0    $zero, $0               /* Index = 0 */
    mtc0    $zero, $5               /* PageMask = 0 (4KB) */
    mtc0    $zero, $2               /* EntryLo0 = 0 (invalid) */
    mtc0    $zero, $3               /* EntryLo1 = 0 (invalid) */
    ori     $t0, $zero, 0x2000
    mtc0    $t0, $10                /* EntryHi = 0x2000 */
    nop; nop; nop; nop
    tlbwi
    nop; nop; nop; nop

    .macro test_tlbp_hazard nops
    ori     $t0, $zero, 0x4000
    mtc0    $t0, $10                /* EntryHi = 0x4000 (miss) */
    nop; nop; nop; nop; nop; nop
    ori     $t1, $zero, 0x2000
    mtc0    $t1, $10                /* EntryHi = 0x2000 (hit) */
    .rept \nops
    nop
    .endr
    tlbp
    nop; nop; nop; nop
    mfc0    $t4, $0                 /* Index (0 = hit, 0x80000000 = miss) */
    save32  $t4
    .endm

    test_tlbp_hazard 0
    test_tlbp_hazard 1
    test_tlbp_hazard 2
    test_tlbp_hazard 3
    test_tlbp_hazard 4

    /* Invalidate TLB entry 0 cleanly */
    mtc0    $zero, $0
    load32  $t0, 0x80000000
    mtc0    $t0, $10
    nop; nop; nop; nop
    tlbwi
    nop; nop; nop; nop

    /* --- 5203C: SW MI_INTR_MASK (CLR_SP) -> ERET (0..4 NOPs) --- */
    /* Raise MI_INTR_SP via SP_STATUS = SET_INTR (0x10), enable MI_INTR_MASK SP */
    .macro test_mi_eret_hazard nops, rec_lbl, tgt_lbl
    load32  $t0, 0xA4040010         /* SP_STATUS */
    ori     $t1, $zero, 0x0010      /* SET_INTR */
    sw      $t1, 0x00($t0)
    load32  $t2, 0xA430000C         /* MI_INTR_MASK */
    ori     $t1, $zero, 0x0002      /* SET_SP_MASK */
    sw      $t1, 0x00($t2)
    /* Set Status: IM2=1 (0x0400), EXL=1 (0x0002), IE=1 (0x0001) */
    mfc0    $t3, $12
    load32  $t1, 0xFFFF00FE
    and     $t3, $t3, $t1
    ori     $t3, $t3, 0x0403
    mtc0    $t3, $12
    nop; nop; nop; nop
    diag_arm \rec_lbl
    la      $t4, \tgt_lbl
    mtc0    $t4, $14                /* EPC = tgt_lbl */
    nop; nop; nop; nop
    ori     $t1, $zero, 0x0001      /* CLR_SP_MASK */
    sw      $t1, 0x00($t2)          /* clear MI SP mask */
    .rept \nops
    nop
    .endr
    eret
    nop
\tgt_lbl:
    nop; nop; nop; nop
\rec_lbl:
    diag_disarm
    /* Clear SP intr and SP mask */
    load32  $t0, 0xA4040010
    ori     $t1, $zero, 0x0008      /* CLR_INTR */
    sw      $t1, 0x00($t0)
    load32  $t2, 0xA430000C
    ori     $t1, $zero, 0x0001      /* CLR_SP_MASK */
    sw      $t1, 0x00($t2)
    lw      $t4, 0x00($s7)          /* exc_count */
    sll     $t4, $t4, 16
    lw      $t5, 0x10($s7)          /* first_epc */
    beq     $t5, $zero, 1f
    nop
    la      $t6, \tgt_lbl
    subu    $t5, $t5, $t6
    andi    $t5, $t5, 0xFFFF
    or      $t4, $t4, $t5
1:
    save32  $t4
    .endm

    test_mi_eret_hazard 0, .L5203c_r0, .L5203c_t0
    test_mi_eret_hazard 1, .L5203c_r1, .L5203c_t1
    test_mi_eret_hazard 2, .L5203c_r2, .L5203c_t2
    test_mi_eret_hazard 3, .L5203c_r3, .L5203c_t3
    test_mi_eret_hazard 4, .L5203c_r4, .L5203c_t4

    /* Restore Status & MI_INTR_MASK */
    mtc0    $s5, $12
    nop; nop; nop; nop
    load32  $t0, 0xA430000C
    ori     $t1, $zero, 0x0555      /* clear all MI masks */
    sw      $t1, 0x00($t0)

    /* =====================================================================
     * 5204 (8): PIF_RAM[0x3F] (0xBFC007FC) post-IPL2 / post-boot status byte
     * ===================================================================== */
    save32  $s0                     /* [0] 0xBFC007FC word at entry */
    save32  $s1                     /* [1] 0xBFC007FF byte at entry */
    save32  $s2                     /* [2] 0xBFC007F8 word at entry */
    save32  $s3                     /* [3] 0xBFC007C0 word at entry */
    save32  $s4                     /* [4] SI_STATUS at entry */

    load32  $t0, 0xA4800000         /* SI base */
    sw      $zero, 0x18($t0)        /* clear SI_STATUS */
    load32  $t1, 0xBFC007FC
    lw      $t4, 0x00($t1)          /* [5] 0xBFC007FC after SI_STATUS=0 */
    save32  $t4

    /* Safe RD64B from PIF_RAM (0x1FC007C0) into 0x0028_5000 */
    load32  $t2, 0x00285000
    sw      $t2, 0x00($t0)          /* SI_DRAM_ADDR */
    load32  $t2, 0x1FC007C0
    sw      $t2, 0x04($t0)          /* SI_PIF_ADDR_RD64B */
    load32  $t5, 50000
.L5204_w1:
    lw      $t4, 0x18($t0)
    andi    $t4, $t4, 0x0003        /* DMA_BUSY | IO_BUSY */
    beq     $t4, $zero, .L5204_w1_done
    addiu   $t5, $t5, -1
    bne     $t5, $zero, .L5204_w1
    nop
.L5204_w1_done:
    sw      $zero, 0x18($t0)        /* clear SI_STATUS */
    load32  $t2, 0xA028503C
    lw      $t4, 0x00($t2)          /* [6] word 15 from RD64B buffer */
    save32  $t4
    lw      $t4, 0x00($t1)          /* [7] 0xBFC007FC via CPU LW after RD64B */
    save32  $t4

    /* Epilogue */
    lw      $s7, 60($sp)
    lw      $s6, 64($sp)
    lw      $s5, 68($sp)
    lw      $s4, 72($sp)
    lw      $s3, 76($sp)
    lw      $s2, 80($sp)
    lw      $s1, 84($sp)
    lw      $s0, 88($sp)
    lw      $ra, 92($sp)
    jr      $ra
    addiu   $sp, $sp, 96
