/*
 * Handwritten MIPS III silicon tie-breaker probe kernel
 * (`next_tiebreak7`, Preflight 5199, Case IDs 5100-5107, 75 words total).
 *
 * Targets the highest-value unverified hardware leads from n64decomp & Avenue 3:
 *   - 5199 ( 1): Preflight magic "TB07" (0x54423037)
 *   - 5100 (10): exec_cache_n64 unaligned VA & Index CACHE on unmapped KUSEG
 *   - 5101 ( 8): Unmapped 0xA500_0508 (64DD ASIC_STATUS) & 0xB0FF_B000 (OOB PI ROM)
 *   - 5102 (10): SP_PC_REG write while RSP running & mtc0 zero, SP_SEMAPHORE in jr delay slot
 *   - 5103 ( 8): PI_STATUS = 0x01 (PI_STATUS_RESET) abort during active 64 KB PI DMA
 *   - 5104 ( 8): Uncached Cart ROM SB/SH write-latch high-byte bleed (0xB3E0_0000)
 *   - 5105 (12): VR4300i Status.RE=1 (Reverse-Endian in User Mode)
 *   - 5106 (10): 2-stage TLB Refill (V=0) -> TLB Invalid handoff + C0_WIRED=2 tlbwr bounds
 *   - 5107 ( 8): 1-step combined RSP mtc0 COP0_DP_STATUS = SET_XBUS|CLR_FREEZE (0x06)
 *
 * Hardware-safe for physical N64 execution via SummerCart64 (`rom-write on`, `--controllers none`):
 *   - Zero RDP-wedging sequences (5107 uses a single 8-byte aligned SyncFull in DMEM
 *     with bounded poll + clean DPC_STATUS=0x0015 teardown).
 *   - Bounded poll loops on all RSP, PI, and DP waits.
 *   - Restores Status (Kernel mode, RE=0), clears all 32 TLB slots, restores Wired=0,
 *     restores all 3 exception vectors (+ cache sync), and halts RSP cleanly.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_tiebreak7
    .globl probe_tiebreak7_end

    .macro save32 reg
    sw      \reg, 0($a0)
    addiu   $a0, $a0, 4
    .endm

    .macro load32 reg, val
    lui     \reg, ((\val >> 16) & 0xffff)
    ori     \reg, \reg, (\val & 0xffff)
    .endm

    .macro publish_vec base, off
    cache   0x19, \off(\base)       /* Hit_Writeback_D */
    sync
    cache   0x10, \off(\base)       /* Hit_Invalidate_I */
    nop
    nop
    nop
    .endm

    /* Arm local ExcDiag at $s7 = 0xA03F_E800 */
    .macro diag_arm rec_lbl, flags=0
    sw      $zero, 0x00($s7)        /* exc_count = 0 */
    ori     $t8, $zero, 4
    sw      $t8, 0x04($s7)          /* max_exc = 4 */
    la      $t8, \rec_lbl
    sw      $t8, 0x08($s7)          /* recovery_pc */
    sw      $zero, 0x0C($s7)        /* first_vec */
    sw      $zero, 0x10($s7)        /* first_cause */
    sw      $zero, 0x14($s7)        /* first_epc */
    sw      $zero, 0x18($s7)        /* first_badvaddr */
    sw      $zero, 0x20($s7)        /* first_status */
    sw      $zero, 0x28($s7)        /* second_vec */
    sw      $zero, 0x2C($s7)        /* second_cause */
    ori     $t8, $zero, \flags
    sw      $t8, 0x40($s7)          /* handler_flags */
    .endm

    .macro diag_disarm
    sw      $zero, 0x08($s7)
    sw      $zero, 0x40($s7)
    .endm

/* =========================================================================
 * Entry: void probe_tiebreak7(uint32_t out[75]);
 * ========================================================================= */
probe_tiebreak7:
    addiu   $sp, $sp, -80
    sw      $s0, 0($sp)
    sw      $s1, 4($sp)
    sw      $s2, 8($sp)
    sw      $s3, 12($sp)
    sw      $s4, 16($sp)
    sw      $s5, 20($sp)
    sw      $s6, 24($sp)
    sw      $s7, 28($sp)
    sw      $ra, 32($sp)

    mfc0    $t0, $12                /* saved Status */
    mfc0    $t1, $16                /* saved Config */
    nop
    sw      $t0, 36($sp)
    sw      $t1, 40($sp)

    /* Save existing exception vectors (0x8000_0000, 0x0080, 0x0180) */
    lui     $t2, 0x8000
    lw      $t4, 0x0000($t2)
    lw      $t5, 0x0004($t2)
    lw      $t6, 0x0080($t2)
    lw      $t7, 0x0084($t2)
    lw      $t8, 0x0180($t2)
    lw      $t9, 0x0184($t2)
    sw      $t4, 44($sp)
    sw      $t5, 48($sp)
    sw      $t6, 52($sp)
    sw      $t7, 56($sp)
    sw      $t8, 60($sp)
    sw      $t9, 64($sp)

    /* Install local 3-vector trampoline */
    la      $t3, .Ltb7_trampoline
    lw      $t8, 0($t3)             /* j .Ltb7_handler */
    lw      $t9, 4($t3)             /* ori $k0, $zero, 2 (TLB Refill) */
    sw      $t8, 0x0000($t2)
    sw      $t9, 0x0004($t2)
    lw      $t9, 8($t3)             /* ori $k0, $zero, 3 (XTLB Refill) */
    sw      $t8, 0x0080($t2)
    sw      $t9, 0x0084($t2)
    lw      $t9, 12($t3)            /* ori $k0, $zero, 1 (General) */
    sw      $t8, 0x0180($t2)
    sw      $t9, 0x0184($t2)
    publish_vec $t2, 0x0000
    publish_vec $t2, 0x0080
    publish_vec $t2, 0x0180

    /* Uncached ExcDiag base */
    load32  $s7, 0xA03FE800

    /* Kernel mode, CU0|CU1|FR, BEV=0, IE=0, EXL=0, RE=0 */
    load32  $t0, 0x34000000
    mtc0    $t0, $12
    nop
    nop
    nop

    /* =====================================================================
     * 5199 (1 word): Preflight magic "TB07" (0x54423037)
     * ===================================================================== */
    load32  $t0, 0x54423037
    save32  $t0

    /* =====================================================================
     * 5100 (10 words): exec_cache_n64 unaligned VA & Index CACHE on KUSEG
     * Each word = (exc_count << 24) | (first_vec << 20) | (exccode << 12) | (badvaddr & 0xFFF)
     * ===================================================================== */
    bal     .Ltlb_clear_all
    nop

    /* Seed scratch line 0x8026_0000 cleanly */
    load32  $s0, 0x80260000
    load32  $t0, 0x12345678
    sw      $t0, 0($s0)

    /* 5100[0]: CACHE 0x00 (Index_Invalidate_I) at unmapped KUSEG 0x0000_0001 */
    diag_arm .L5100_0_done
    ori     $t0, $zero, 0x0001
    cache   0x00, 0($t0)
.L5100_0_done:
    diag_disarm
    bal     .Lpack_exc_badva
    nop
    save32  $v0

    /* 5100[1]: CACHE 0x01 (Index_Writeback_Invalidate_D) at unmapped KUSEG 0x0000_0001 */
    diag_arm .L5100_1_done
    ori     $t0, $zero, 0x0001
    cache   0x01, 0($t0)
.L5100_1_done:
    diag_disarm
    bal     .Lpack_exc_badva
    nop
    save32  $v0

    /* 5100[2]: CACHE 0x01 (Index_Writeback_Invalidate_D) at unmapped KUSEG 0x0000_0000 */
    diag_arm .L5100_2_done
    cache   0x01, 0($zero)
.L5100_2_done:
    diag_disarm
    bal     .Lpack_exc_badva
    nop
    save32  $v0

    /* 5100[3]: CACHE 0x0D (Create_Dirty_Exclusive_D) at unaligned KSEG0 0x8026_0001 */
    diag_arm .L5100_3_done
    cache   0x0D, 1($s0)
.L5100_3_done:
    diag_disarm
    bal     .Lpack_exc_badva
    nop
    save32  $v0

    /* 5100[4]: CACHE 0x11 (Hit_Invalidate_D) at unaligned KSEG0 0x8026_0001 */
    diag_arm .L5100_4_done
    cache   0x11, 1($s0)
.L5100_4_done:
    diag_disarm
    bal     .Lpack_exc_badva
    nop
    save32  $v0

    /* 5100[5]: CACHE 0x15 (Hit_Writeback_Invalidate_D) at unaligned KSEG0 0x8026_0002 */
    diag_arm .L5100_5_done
    cache   0x15, 2($s0)
.L5100_5_done:
    diag_disarm
    bal     .Lpack_exc_badva
    nop
    save32  $v0

    /* 5100[6]: CACHE 0x19 (Hit_Writeback_D) at unaligned KSEG0 0x8026_0003 */
    diag_arm .L5100_6_done
    cache   0x19, 3($s0)
.L5100_6_done:
    diag_disarm
    bal     .Lpack_exc_badva
    nop
    save32  $v0

    /* 5100[7]: CACHE 0x10 (Hit_Invalidate_I) at unaligned KSEG0 0x8026_0001 */
    diag_arm .L5100_7_done
    cache   0x10, 1($s0)
.L5100_7_done:
    diag_disarm
    bal     .Lpack_exc_badva
    nop
    save32  $v0

    /* 5100[8]: CACHE 0x15 (Hit_Writeback_Invalidate_D) at unmapped KUSEG 0x0000_1000 */
    diag_arm .L5100_8_done
    ori     $t0, $zero, 0x1000
    cache   0x15, 0($t0)
.L5100_8_done:
    diag_disarm
    bal     .Lpack_exc_badva
    nop
    save32  $v0

    /* 5100[9]: CACHE 0x15 (Hit_Writeback_Invalidate_D) at unmapped KUSEG 0x0000_1001 */
    diag_arm .L5100_9_done
    ori     $t0, $zero, 0x1001
    cache   0x15, 0($t0)
.L5100_9_done:
    diag_disarm
    bal     .Lpack_exc_badva
    nop
    save32  $v0

    /* =====================================================================
     * 5101 (8 words): Unmapped 0xA500_0508 (64DD ASIC_STATUS) & 0xB0FF_B000
     * ===================================================================== */
    bal     .Lpi_wait_idle
    nop
    load32  $s0, 0xA5000500
    lw      $t0, 0x08($s0)          /* 5101[0]: 0xA500_0508 ASIC_STATUS */
    save32  $t0
    lw      $t0, 0x00($s0)          /* 5101[1]: 0xA500_0500 ASIC_DATA */
    save32  $t0
    lw      $t0, 0x0C($s0)          /* 5101[2]: 0xA500_050C ASIC_CMD */
    save32  $t0
    lw      $t0, 0x10($s0)          /* 5101[3]: 0xA500_0510 ASIC_BM_STATUS */
    save32  $t0
    load32  $s1, 0xB0FFB000
    lw      $t0, 0x00($s1)          /* 5101[4]: 0xB0FF_B000 OOB PI ROM */
    save32  $t0
    lw      $t0, 0x04($s1)          /* 5101[5]: 0xB0FF_B004 OOB PI ROM +4 */
    save32  $t0
    load32  $s2, 0xB0000000
    lw      $t0, 0x00($s2)          /* 5101[6]: 0xB000_0000 PI ROM header (0x80371240) */
    save32  $t0
    lw      $t0, 0x40($s0)          /* 5101[7]: 0xA500_0540 ASIC_ID_REG */
    save32  $t0

    /* =====================================================================
     * 5102 (10 words): SP_PC_REG write while RSP running & mtc0 zero, SP_SEMAPHORE in jr delay slot
     * ===================================================================== */
    load32  $s0, 0xA4040000         /* SP_REG base */
    load32  $s1, 0xA4080000         /* SP_PC_REG */
    load32  $s2, 0xA4000000         /* SP_DMEM */
    load32  $s3, 0xA4001000         /* SP_IMEM */

    /* Halt RSP & clear semaphore */
    ori     $t0, $zero, 0x0002      /* SET_HALT */
    sw      $t0, 0x10($s0)          /* SP_STATUS */
    sw      $zero, 0x1C($s0)        /* SP_SEMAPHORE = 0 */

    /* Zero DMEM[0x00..0x0C] */
    sw      $zero, 0x00($s2)
    sw      $zero, 0x04($s2)
    sw      $zero, 0x08($s2)
    sw      $zero, 0x0C($s2)

    /* Load RSP program A at IMEM 0x000 (bounded 1024-iter loop -> DMEM[0]=0x1111, break) */
    load32  $t0, 0x34010000         /* 0x000: ori  $1, $0, 0 */
    sw      $t0, 0x00($s3)
    load32  $t0, 0x34020400         /* 0x004: ori  $2, $0, 0x0400 */
    sw      $t0, 0x04($s3)
    load32  $t0, 0x20210001         /* 0x008: addi $1, $1, 1 */
    sw      $t0, 0x08($s3)
    load32  $t0, 0x1422FFFE         /* 0x00C: bne  $1, $2, 0x008 */
    sw      $t0, 0x0C($s3)
    sw      $zero, 0x10($s3)        /* 0x010: nop */
    load32  $t0, 0x34031111         /* 0x014: ori  $3, $0, 0x1111 */
    sw      $t0, 0x14($s3)
    load32  $t0, 0xAC030000         /* 0x018: sw   $3, 0x00($0) */
    sw      $t0, 0x18($s3)
    load32  $t0, 0x0000000D         /* 0x01C: break */
    sw      $t0, 0x1C($s3)

    /* Load RSP program B at IMEM 0x040 (DMEM[4]=0x2222, break) */
    load32  $t0, 0x34032222         /* 0x040: ori  $3, $0, 0x2222 */
    sw      $t0, 0x40($s3)
    load32  $t0, 0xAC030004         /* 0x044: sw   $3, 0x04($0) */
    sw      $t0, 0x44($s3)
    load32  $t0, 0x0000000D         /* 0x048: break */
    sw      $t0, 0x48($s3)

    /* Test 1: Start RSP at 0x000, immediately write SP_PC_REG = 0x040 while running */
    sw      $zero, 0x00($s1)        /* SP_PC = 0x000 */
    ori     $t0, $zero, 0x0005      /* CLR_HALT | CLR_BROKE */
    sw      $t0, 0x10($s0)          /* Start RSP */
    ori     $t1, $zero, 0x0040
    sw      $t1, 0x00($s1)          /* Write SP_PC = 0x040 while running! */
    bal     .Lsp_wait_halt
    nop
    lw      $t0, 0x00($s2)          /* 5102[0]: DMEM[0] (0x1111 if PC write ignored) */
    save32  $t0
    lw      $t0, 0x04($s2)          /* 5102[1]: DMEM[4] (0x2222 if PC write took effect) */
    save32  $t0
    lw      $t0, 0x00($s1)          /* 5102[2]: SP_PC after halt */
    save32  $t0

    /* Test 2 (control): Write SP_PC_REG = 0x040 while halted */
    sw      $zero, 0x04($s2)
    ori     $t1, $zero, 0x0040
    sw      $t1, 0x00($s1)          /* SP_PC = 0x040 while halted */
    lw      $t0, 0x00($s1)          /* 5102[3]: SP_PC readback while halted */
    save32  $t0
    ori     $t0, $zero, 0x0005      /* CLR_HALT | CLR_BROKE */
    sw      $t0, 0x10($s0)
    bal     .Lsp_wait_halt
    nop
    lw      $t0, 0x04($s2)          /* 5102[4]: DMEM[4] (should be 0x2222) */
    save32  $t0
    lw      $t0, 0x00($s1)          /* 5102[5]: SP_PC after halted-start run (0x04C) */
    save32  $t0

    /* Test 3: mtc0 $0, SP_SEMAPHORE ($7) in jr delay slot (perfect_dark/rspboot.s:40-41) */
    load32  $t0, 0x34040090         /* 0x080: ori  $4, $0, 0x090 */
    sw      $t0, 0x80($s3)
    load32  $t0, 0x00800008         /* 0x084: jr   $4 */
    sw      $t0, 0x84($s3)
    load32  $t0, 0x40803800         /* 0x088: mtc0 $0, $7 (SP_SEMAPHORE = 0 in jr delay slot) */
    sw      $t0, 0x88($s3)
    sw      $zero, 0x8C($s3)        /* 0x08C: nop */
    load32  $t0, 0x40053800         /* 0x090: mfc0 $5, $7 (try acquire SP_SEMAPHORE) */
    sw      $t0, 0x90($s3)
    load32  $t0, 0xAC050008         /* 0x094: sw   $5, 0x08($0) */
    sw      $t0, 0x94($s3)
    load32  $t0, 0x40803800         /* 0x098: mtc0 $0, $7 (release cleanly) */
    sw      $t0, 0x98($s3)
    load32  $t0, 0x0000000D         /* 0x09C: break */
    sw      $t0, 0x9C($s3)

    sw      $zero, 0x1C($s0)        /* Ensure SP_SEMAPHORE = 0 */
    lw      $t0, 0x1C($s0)          /* 5102[6]: CPU acquire semaphore (should be 0) */
    save32  $t0
    lw      $t0, 0x1C($s0)          /* 5102[7]: CPU re-read semaphore while locked (should be 1) */
    save32  $t0
    ori     $t1, $zero, 0x0080
    sw      $t1, 0x00($s1)          /* SP_PC = 0x080 */
    ori     $t0, $zero, 0x0005      /* CLR_HALT | CLR_BROKE */
    sw      $t0, 0x10($s0)
    bal     .Lsp_wait_halt
    nop
    lw      $t0, 0x08($s2)          /* 5102[8]: DMEM[8] (RSP mfc0 $7 after jr+delay-slot mtc0) */
    save32  $t0
    lw      $t0, 0x1C($s0)          /* 5102[9]: CPU semaphore after RSP (should be 0) */
    save32  $t0
    sw      $zero, 0x1C($s0)        /* Release SP_SEMAPHORE cleanly */

    /* =====================================================================
     * 5103 (8 words): PI_STATUS = 0x01 (PI_STATUS_RESET) abort during 64KB PI DMA
     * ===================================================================== */
    load32  $s0, 0xA4600000         /* PI base */
    load32  $s1, 0xA4300000         /* MI base */
    load32  $s2, 0xA0270000         /* 64KB scratch RDRAM (uncached) */
    load32  $s3, 0xA5A55A5A

    bal     .Lpi_wait_idle
    nop
    ori     $t0, $zero, 0x0002      /* PI_STATUS_CLR_INTR */
    sw      $t0, 0x10($s0)
    sw      $s3, 0x0000($s2)        /* Canary at start */
    load32  $t1, 0xA027FFFC
    sw      $s3, 0x0000($t1)        /* Canary at end */

    lw      $t0, 0x10($s0)          /* 5103[0]: PI_STATUS before DMA */
    save32  $t0
    lw      $t0, 0x08($s1)          /* MI_INTR */
    andi    $t0, $t0, 0x0010        /* 5103[1]: MI_INTR_PI before DMA */
    save32  $t0

    /* Start 64 KB PI DMA: Cart 0x1000_0000 -> RDRAM 0x0027_0000 */
    load32  $t0, 0x00270000
    sw      $t0, 0x00($s0)          /* PI_DRAM_ADDR */
    load32  $t0, 0x10000000
    sw      $t0, 0x04($s0)          /* PI_CART_ADDR */
    load32  $t0, 0x0000FFFF
    sw      $t0, 0x0C($s0)          /* PI_WR_LEN = 64 KB */

    /* Immediately abort with PI_STATUS = 0x01 (PI_STATUS_RESET only) */
    ori     $t0, $zero, 0x0001
    sw      $t0, 0x10($s0)

    lw      $t0, 0x10($s0)          /* 5103[2]: PI_STATUS immediately after RESET */
    save32  $t0
    lw      $t0, 0x08($s1)
    andi    $t0, $t0, 0x0010        /* 5103[3]: MI_INTR_PI immediately after RESET */
    save32  $t0

    bal     .Lpi_wait_idle
    nop
    lw      $t0, 0x10($s0)          /* 5103[4]: PI_STATUS after idle */
    save32  $t0
    lw      $t0, 0x08($s1)
    andi    $t0, $t0, 0x0010        /* 5103[5]: MI_INTR_PI after idle */
    save32  $t0

    load32  $t1, 0xA027FFFC
    lw      $t0, 0x0000($t1)
    xor     $t0, $t0, $s3
    sltiu   $t0, $t0, 1             /* 5103[6]: 1 if end canary untouched (aborted), 0 if overwritten */
    save32  $t0

    /* Clean teardown: clear PI intr */
    ori     $t0, $zero, 0x0002
    sw      $t0, 0x10($s0)
    lw      $t0, 0x08($s1)
    andi    $t0, $t0, 0x0010        /* 5103[7]: MI_INTR_PI after CLR_INTR (0) */
    save32  $t0

    /* =====================================================================
     * 5104 (8 words): Uncached Cart ROM SB/SH write-latch high-byte bleed
     * Safe SC64 scratch at 0xB3E0_0000 (away from N64P 0xB300_0000 & nonce 0xB3F0_0FC0)
     * ===================================================================== */
    load32  $s0, 0xB3E00000
    load32  $s1, 0x11223344
    load32  $s2, 0xDEADBEEF

    bal     .Lpi_wait_idle
    nop
    sw      $s1, 0x00($s0)
    bal     .Lpi_wait_idle
    nop
    lw      $t0, 0x00($s0)          /* 5104[0]: SW 0x11223344 readback */
    save32  $t0

    sb      $s2, 0x01($s0)          /* SB 0xDEADBEEF at +1 */
    bal     .Lpi_wait_idle
    nop
    lw      $t0, 0x00($s0)          /* 5104[1]: readback after SB +1 */
    save32  $t0

    sw      $s1, 0x04($s0)
    bal     .Lpi_wait_idle
    nop
    sb      $s2, 0x06($s0)          /* SB 0xDEADBEEF at +2 */
    bal     .Lpi_wait_idle
    nop
    lw      $t0, 0x04($s0)          /* 5104[2]: readback after SB +2 */
    save32  $t0

    sw      $s1, 0x08($s0)
    bal     .Lpi_wait_idle
    nop
    sb      $s2, 0x0B($s0)          /* SB 0xDEADBEEF at +3 */
    bal     .Lpi_wait_idle
    nop
    lw      $t0, 0x08($s0)          /* 5104[3]: readback after SB +3 */
    save32  $t0

    sw      $s1, 0x0C($s0)
    bal     .Lpi_wait_idle
    nop
    sh      $s2, 0x0C($s0)          /* SH 0xDEADBEEF at +0 */
    bal     .Lpi_wait_idle
    nop
    lw      $t0, 0x0C($s0)          /* 5104[4]: readback after SH +0 */
    save32  $t0

    sw      $s1, 0x10($s0)
    bal     .Lpi_wait_idle
    nop
    sh      $s2, 0x12($s0)          /* SH 0xDEADBEEF at +2 */
    bal     .Lpi_wait_idle
    nop
    lw      $t0, 0x10($s0)          /* 5104[5]: readback after SH +2 */
    save32  $t0

    sw      $s1, 0x14($s0)
    bal     .Lpi_wait_idle
    nop
    sb      $s2, 0x14($s0)          /* SB 0xDEADBEEF at +0 */
    bal     .Lpi_wait_idle
    nop
    lw      $t0, 0x14($s0)          /* 5104[6]: readback after SB +0 */
    save32  $t0

    /* Zero scratch & record PI_STATUS */
    sw      $zero, 0x00($s0)
    bal     .Lpi_wait_idle
    nop
    sw      $zero, 0x04($s0)
    bal     .Lpi_wait_idle
    nop
    sw      $zero, 0x08($s0)
    bal     .Lpi_wait_idle
    nop
    sw      $zero, 0x0C($s0)
    bal     .Lpi_wait_idle
    nop
    sw      $zero, 0x10($s0)
    bal     .Lpi_wait_idle
    nop
    sw      $zero, 0x14($s0)
    bal     .Lpi_wait_idle
    nop
    load32  $t1, 0xA4600010
    lw      $t0, 0x00($t1)          /* 5104[7]: PI_STATUS after cleanup */
    save32  $t0

    /* =====================================================================
     * 5105 (12 words): VR4300i Status.RE=1 (Reverse-Endian in User Mode)
     * ===================================================================== */
    bal     .Ltlb_clear_all
    nop

    /* Copy User Mode snippet to physical 0x0026_2000 (KSEG1 0xA026_2000) */
    la      $t0, .L5105_user_code
    la      $t1, .L5105_user_code_end
    load32  $t2, 0xA0262000
.L5105_copy:
    lw      $t3, 0($t0)
    sw      $t3, 0($t2)
    addiu   $t0, $t0, 4
    addiu   $t2, $t2, 4
    bne     $t0, $t1, .L5105_copy
    nop

    /* Pre-fill data page at physical 0x0026_3000 (KSEG1 0xA026_3000) */
    load32  $s0, 0xA0263000
    load32  $t0, 0x11223344
    sw      $t0, 0x00($s0)
    load32  $t0, 0x55667788
    sw      $t0, 0x04($s0)
    load32  $t0, 0xAABBCCDD
    sw      $t0, 0x08($s0)
    sw      $zero, 0x0C($s0)
    sw      $zero, 0x10($s0)
    sw      $zero, 0x14($s0)
    sw      $zero, 0x18($s0)
    sw      $zero, 0x20($s0)
    sw      $zero, 0x24($s0)
    sw      $zero, 0x28($s0)
    sw      $zero, 0x2C($s0)
    sw      $zero, 0x30($s0)

    /* Map TLB slot 0: VPN2 = 0x0001_0000 (4KB pages, uncached C=2, D=1, V=1, G=1)
     * Even page 0x0001_0000 -> phys 0x0026_2000 (PFN = 0x262, EntryLo0 = (0x262<<6)|0x17)
     * Odd  page 0x0001_1000 -> phys 0x0026_3000 (PFN = 0x263, EntryLo1 = (0x263<<6)|0x17) */
    mtc0    $zero, $0               /* Index = 0 */
    mtc0    $zero, $5               /* PageMask = 0 (4KB) */
    load32  $t0, 0x00010000
    mtc0    $t0, $10                /* EntryHi = 0x0001_0000 */
    load32  $t0, ((0x262 << 6) | 0x17)
    mtc0    $t0, $2                 /* EntryLo0 */
    load32  $t0, ((0x263 << 6) | 0x17)
    mtc0    $t0, $3                 /* EntryLo1 */
    nop
    nop
    tlbwi
    nop
    nop
    nop

    /* Arm handler with flag bit 0 (clear KSU & RE before ERET to .L5105_done) */
    diag_arm .L5105_done, 1

    /* Enter User Mode (KSU=2, RE=1, EXL=1 -> ERET clears EXL and jumps to 0x0001_0000) */
    load32  $t0, 0x00010000
    mtc0    $t0, $14                /* EPC = 0x0001_0000 */
    load32  $t0, 0x36000012         /* CU0|CU1|FR|RE=1|KSU=User(0x10)|EXL=1(0x02) */
    mtc0    $t0, $12                /* Status */
    nop
    nop
    nop
    eret
    nop

.L5105_done:
    diag_disarm
    /* Record 8 words from User Mode RE=1 execution + 1 exc word */
    lw      $t0, 0x20($s0)          /* 5105[0]: User RE=1 LB  0(0x11223344) */
    save32  $t0
    lw      $t0, 0x24($s0)          /* 5105[1]: User RE=1 LBU 1(0x11223344) */
    save32  $t0
    lw      $t0, 0x28($s0)          /* 5105[2]: User RE=1 LH  0(0x11223344) */
    save32  $t0
    lw      $t0, 0x2C($s0)          /* 5105[3]: User RE=1 LHU 2(0x11223344) */
    save32  $t0
    lw      $t0, 0x30($s0)          /* 5105[4]: User RE=1 LW  0(0x11223344) */
    save32  $t0
    lw      $t0, 0x0C($s0)          /* 5105[5]: User RE=1 SB 0xAA@+0, 0xBB@+1 */
    save32  $t0
    lw      $t0, 0x10($s0)          /* 5105[6]: User RE=1 SH 0xCCDD@+0, 0xEEFF@+2 */
    save32  $t0
    lw      $t0, 0x14($s0)          /* 5105[7]: User RE=1 SW 0x12345678@+0 */
    save32  $t0
    lw      $t0, 0x00($s7)          /* exc_count (should be 1) */
    sll     $t0, $t0, 16
    lw      $t1, 0x10($s7)          /* first_cause */
    srl     $t1, $t1, 2
    andi    $t1, $t1, 0x1F          /* ExcCode (8 = Syscall) */
    or      $t0, $t0, $t1           /* 5105[8]: (exc_count<<16)|ExcCode */
    save32  $t0

    /* Control: Kernel Mode with RE=1 (must NOT reverse-endian!) */
    load32  $t0, 0x36000000         /* CU0|CU1|FR|RE=1|KSU=Kernel(0) */
    mtc0    $t0, $12
    nop
    nop
    nop
    lb      $t1, 0x00($s0)          /* 5105[9]:  Kernel RE=1 LB 0(0x11223344) = 0x11 */
    lh      $t2, 0x00($s0)          /* 5105[10]: Kernel RE=1 LH 0(0x11223344) = 0x1122 */
    lw      $t3, 0x00($s0)          /* 5105[11]: Kernel RE=1 LW 0(0x11223344) = 0x11223344 */
    /* Restore Kernel Mode RE=0 immediately */
    load32  $t0, 0x34000000
    mtc0    $t0, $12
    nop
    nop
    nop
    save32  $t1
    save32  $t2
    save32  $t3

    bal     .Ltlb_clear_all
    nop

    /* =====================================================================
     * 5106 (10 words): 2-stage TLB Refill (V=0) -> TLB Invalid + C0_WIRED=2 tlbwr
     * ===================================================================== */
    /* Part A: 2-stage TLB Refill (0x8000_0000) -> V=0 -> TLB Invalid (0x8000_0180) */
    diag_arm .L5106_refill_done, 2
    load32  $t0, 0x00020000
    lw      $t1, 0($t0)             /* Fault 1: TLB Refill -> installs V=0 -> Fault 2: TLB Invalid */
.L5106_refill_done:
    diag_disarm
    lw      $t0, 0x00($s7)          /* 5106[0]: exc_count (2) */
    save32  $t0
    lw      $t0, 0x0C($s7)          /* 5106[1]: first_vec (2 = TLB Refill) */
    save32  $t0
    lw      $t0, 0x10($s7)
    srl     $t0, $t0, 2
    andi    $t0, $t0, 0x1F          /* 5106[2]: first ExcCode (2 = TLBL) */
    save32  $t0
    lw      $t0, 0x28($s7)          /* 5106[3]: second_vec (1 = General 0x8000_0180) */
    save32  $t0
    lw      $t0, 0x2C($s7)
    srl     $t0, $t0, 2
    andi    $t0, $t0, 0x1F          /* 5106[4]: second ExcCode (2 = TLBL) */
    save32  $t0
    lw      $t0, 0x18($s7)          /* 5106[5]: first_badvaddr (0x0002_0000) */
    save32  $t0

    /* Part B: C0_WIRED = 2 tlbwr slot bounds */
    bal     .Ltlb_clear_all
    nop
    ori     $t0, $zero, 2
    mtc0    $t0, $6                 /* C0_WIRED = 2 */
    nop
    nop

    /* Install sentinel entries in slots 0 and 1 */
    mtc0    $zero, $0               /* Index = 0 */
    mtc0    $zero, $5               /* PageMask = 0 */
    load32  $t0, 0x00100000
    mtc0    $t0, $10                /* EntryHi = 0x0010_0000 */
    ori     $t0, $zero, 0x0017
    mtc0    $t0, $2
    mtc0    $t0, $3
    nop
    tlbwi
    ori     $t0, $zero, 1
    mtc0    $t0, $0                 /* Index = 1 */
    load32  $t0, 0x00102000
    mtc0    $t0, $10                /* EntryHi = 0x0010_2000 */
    nop
    tlbwi
    nop

    /* Execute 40 tlbwr instructions with distinct VPN2 >= 0x0020_0000 */
    load32  $t1, 0x00200000
    ori     $t2, $zero, 40
    ori     $s2, $zero, 1           /* random_in_bounds = 1 */
.L5106_tlbwr_lp:
    mfc0    $t3, $1                 /* C0_RANDOM */
    sltiu   $t4, $t3, 2             /* Random < 2? */
    bne     $t4, $zero, .L5106_oob
    nop
    sltiu   $t4, $t3, 32            /* Random < 32? */
    beq     $t4, $zero, .L5106_oob
    nop
    b       .L5106_do_wr
    nop
.L5106_oob:
    or      $s2, $zero, $zero
.L5106_do_wr:
    mtc0    $t1, $10                /* EntryHi */
    mtc0    $zero, $2
    mtc0    $zero, $3
    nop
    tlbwr
    addiu   $t1, $t1, 0x2000
    addiu   $t2, $t2, -1
    bne     $t2, $zero, .L5106_tlbwr_lp
    nop

    /* Read back slot 0 & slot 1 EntryHi */
    mtc0    $zero, $0
    nop
    tlbr
    nop
    mfc0    $t0, $10                /* 5106[6]: slot 0 EntryHi (0x0010_0000) */
    save32  $t0
    ori     $t1, $zero, 1
    mtc0    $t1, $0
    nop
    tlbr
    nop
    mfc0    $t0, $10                /* 5106[7]: slot 1 EntryHi (0x0010_2000) */
    save32  $t0

    /* Check if any slot in 2..31 has VPN2 >= 0x0020_0000 */
    ori     $t1, $zero, 2
    ori     $t2, $zero, 32
    or      $s3, $zero, $zero
    load32  $t4, 0x00200000
.L5106_chk_lp:
    mtc0    $t1, $0
    nop
    tlbr
    nop
    mfc0    $t3, $10
    sltu    $t5, $t3, $t4           /* EntryHi < 0x0020_0000? */
    bne     $t5, $zero, .L5106_chk_next
    nop
    ori     $s3, $zero, 1
.L5106_chk_next:
    addiu   $t1, $t1, 1
    bne     $t1, $t2, .L5106_chk_lp
    nop

    mfc0    $t0, $6                 /* C0_WIRED readback (2) */
    sll     $t0, $t0, 16
    sll     $s2, $s2, 8
    or      $t0, $t0, $s2
    or      $t0, $t0, $s3           /* 5106[8]: (wired<<16)|(rand_ok<<8)|any_written */
    save32  $t0

    /* Restore C0_WIRED = 0 and clear all TLB slots */
    mtc0    $zero, $6
    nop
    nop
    mfc0    $t0, $6                 /* 5106[9]: C0_WIRED after restore (0) */
    save32  $t0
    bal     .Ltlb_clear_all
    nop

    /* =====================================================================
     * 5107 (8 words): 1-step combined RSP mtc0 COP0_DP_STATUS = SET_XBUS|CLR_FREEZE (0x06)
     * Safe 1-command SyncFull (0x29000000_00000000) in DMEM + clean DPC_STATUS=0x0015 teardown.
     * ===================================================================== */
    load32  $s0, 0xA4040000         /* SP_REG */
    load32  $s1, 0xA4080000         /* SP_PC */
    load32  $s2, 0xA4000000         /* SP_DMEM */
    load32  $s3, 0xA4001000         /* SP_IMEM */
    load32  $s4, 0xA4100000         /* DPC_REG */
    load32  $s5, 0xA4300000         /* MI_REG */

    /* Halt RSP & set clean DPC baseline */
    ori     $t0, $zero, 0x0002
    sw      $t0, 0x10($s0)          /* SP_STATUS = SET_HALT */
    ori     $t0, $zero, 0x0015      /* CLR_XBUS | CLR_FREEZE | CLR_FLUSH */
    sw      $t0, 0x0C($s4)          /* DPC_STATUS */
    ori     $t0, $zero, 0x0800      /* MI_CLR_DP_INTR */
    sw      $t0, 0x00($s5)          /* MI_INIT_MODE */

    lw      $t0, 0x0C($s4)
    andi    $t0, $t0, 0x001F        /* 5107[0]: DPC_STATUS & 0x1F baseline */
    save32  $t0

    /* Set FREEZE=1 before RSP runs */
    ori     $t0, $zero, 0x0008      /* SET_FREEZE */
    sw      $t0, 0x0C($s4)
    lw      $t0, 0x0C($s4)
    andi    $t0, $t0, 0x001F        /* 5107[1]: DPC_STATUS & 0x1F after SET_FREEZE */
    save32  $t0

    /* Place single valid 8-byte aligned SyncFull in DMEM[0x00..0x07] */
    load32  $t0, 0x29000000
    sw      $t0, 0x00($s2)
    sw      $zero, 0x04($s2)
    sw      $zero, 0x10($s2)
    sw      $zero, 0x14($s2)

    /* Load RSP program at IMEM 0x000 */
    load32  $t0, 0x34010006         /* 0x000: ori  $1, $0, 0x0006 (SET_XBUS|CLR_FREEZE) */
    sw      $t0, 0x00($s3)
    load32  $t0, 0x40815800         /* 0x004: mtc0 $1, $11 (COP0_DP_STATUS) */
    sw      $t0, 0x04($s3)
    load32  $t0, 0x40025800         /* 0x008: mfc0 $2, $11 */
    sw      $t0, 0x08($s3)
    load32  $t0, 0xAC020010         /* 0x00C: sw   $2, 0x10($0) */
    sw      $t0, 0x0C($s3)
    load32  $t0, 0x34030000         /* 0x010: ori  $3, $0, 0x0000 */
    sw      $t0, 0x10($s3)
    load32  $t0, 0x40834000         /* 0x014: mtc0 $3, $8 (COP0_DP_START = 0) */
    sw      $t0, 0x14($s3)
    load32  $t0, 0x34040008         /* 0x018: ori  $4, $0, 0x0008 */
    sw      $t0, 0x18($s3)
    load32  $t0, 0x40844800         /* 0x01C: mtc0 $4, $9 (COP0_DP_END = 8) */
    sw      $t0, 0x1C($s3)
    load32  $t0, 0x40055800         /* 0x020: mfc0 $5, $11 */
    sw      $t0, 0x20($s3)
    load32  $t0, 0xAC050014         /* 0x024: sw   $5, 0x14($0) */
    sw      $t0, 0x24($s3)
    load32  $t0, 0x0000000D         /* 0x028: break */
    sw      $t0, 0x28($s3)

    sw      $zero, 0x00($s1)        /* SP_PC = 0x000 */
    ori     $t0, $zero, 0x0005      /* CLR_HALT | CLR_BROKE */
    sw      $t0, 0x10($s0)
    bal     .Lsp_wait_halt
    nop

    /* Bounded poll for MI_INTR_DP (bit 5 = 0x20) */
    ori     $t1, $zero, 4096
.L5107_dp_wait:
    lw      $t0, 0x08($s5)          /* MI_INTR */
    andi    $t0, $t0, 0x0020
    bne     $t0, $zero, .L5107_dp_done
    nop
    addiu   $t1, $t1, -1
    bne     $t1, $zero, .L5107_dp_wait
    nop
.L5107_dp_done:
    lw      $t0, 0x10($s2)
    andi    $t0, $t0, 0x001F        /* 5107[2]: DPC_STATUS & 0x1F right after 1-step mtc0 0x06 */
    save32  $t0
    lw      $t0, 0x14($s2)
    andi    $t0, $t0, 0x001F        /* 5107[3]: DPC_STATUS & 0x1F right after START=0/END=8 */
    save32  $t0
    lw      $t0, 0x08($s4)          /* 5107[4]: DPC_CURRENT after bounded wait */
    save32  $t0
    lw      $t0, 0x08($s5)
    andi    $t0, $t0, 0x0020        /* 5107[5]: MI_INTR_DP (0x20 if SyncFull completed) */
    save32  $t0
    lw      $t0, 0x0C($s4)
    andi    $t0, $t0, 0x001F        /* 5107[6]: DPC_STATUS & 0x1F after bounded wait */
    save32  $t0

    /* Clean teardown: CLR_XBUS | CLR_FREEZE | CLR_FLUSH + clear DP intr */
    ori     $t0, $zero, 0x0015
    sw      $t0, 0x0C($s4)
    ori     $t0, $zero, 0x0800
    sw      $t0, 0x00($s5)
    lw      $t0, 0x0C($s4)
    andi    $t0, $t0, 0x001F        /* 5107[7]: DPC_STATUS & 0x1F after teardown */
    save32  $t0

    /* =====================================================================
     * Epilogue: restore exception vectors, Status, Config, callee-saved regs
     * ===================================================================== */
    lui     $t2, 0x8000
    lw      $t4, 44($sp)
    lw      $t5, 48($sp)
    lw      $t6, 52($sp)
    lw      $t7, 56($sp)
    lw      $t8, 60($sp)
    lw      $t9, 64($sp)
    sw      $t4, 0x0000($t2)
    sw      $t5, 0x0004($t2)
    sw      $t6, 0x0080($t2)
    sw      $t7, 0x0084($t2)
    sw      $t8, 0x0180($t2)
    sw      $t9, 0x0184($t2)
    publish_vec $t2, 0x0000
    publish_vec $t2, 0x0080
    publish_vec $t2, 0x0180

    lw      $t0, 36($sp)
    lw      $t1, 40($sp)
    mtc0    $t0, $12                /* restore Status */
    mtc0    $t1, $16                /* restore Config */
    nop
    nop
    nop

    lw      $s0, 0($sp)
    lw      $s1, 4($sp)
    lw      $s2, 8($sp)
    lw      $s3, 12($sp)
    lw      $s4, 16($sp)
    lw      $s5, 20($sp)
    lw      $s6, 24($sp)
    lw      $s7, 28($sp)
    lw      $ra, 32($sp)
    addiu   $sp, $sp, 80
    jr      $ra
    nop

/* =========================================================================
 * User Mode RE=1 snippet (copied to physical 0x0026_2000, run at 0x0001_0000)
 * ========================================================================= */
    .balign 4
.L5105_user_code:
    lui     $t0, 0x0001
    ori     $t0, $t0, 0x1000        /* $t0 = 0x0001_1000 (data page) */
    lb      $t1, 0x00($t0)
    sw      $t1, 0x20($t0)
    lbu     $t2, 0x01($t0)
    sw      $t2, 0x24($t0)
    lh      $t3, 0x00($t0)
    sw      $t3, 0x28($t0)
    lhu     $t4, 0x02($t0)
    sw      $t4, 0x2C($t0)
    lw      $t5, 0x00($t0)
    sw      $t5, 0x30($t0)
    ori     $t6, $zero, 0x00AA
    sb      $t6, 0x0C($t0)
    ori     $t7, $zero, 0x00BB
    sb      $t7, 0x0D($t0)
    ori     $t8, $zero, 0xCCDD
    sh      $t8, 0x10($t0)
    ori     $t9, $zero, 0xEEFF
    sh      $t9, 0x12($t0)
    lui     $t6, 0x1234
    ori     $t6, $t6, 0x5678
    sw      $t6, 0x14($t0)
    syscall
    nop
.L5105_user_code_end:

/* =========================================================================
 * Helpers: pack ExcDiag, clear TLB, wait PI idle, wait SP halt
 * ========================================================================= */
.Lpack_exc_badva:
    lw      $v0, 0x00($s7)          /* exc_count */
    beq     $v0, $zero, .Lpack_zero
    nop
    sll     $v0, $v0, 24
    lw      $t8, 0x0C($s7)          /* first_vec */
    andi    $t8, $t8, 0xF
    sll     $t8, $t8, 20
    or      $v0, $v0, $t8
    lw      $t8, 0x10($s7)          /* first_cause */
    srl     $t8, $t8, 2
    andi    $t8, $t8, 0x1F
    sll     $t8, $t8, 12
    or      $v0, $v0, $t8
    lw      $t8, 0x18($s7)          /* first_badvaddr */
    andi    $t8, $t8, 0xFFF
    or      $v0, $v0, $t8
    jr      $ra
    nop
.Lpack_zero:
    jr      $ra
    or      $v0, $zero, $zero

.Ltlb_clear_all:
    or      $t8, $zero, $zero
    ori     $t9, $zero, 32
    load32  $t7, 0x80000000
    mtc0    $zero, $5               /* PageMask = 0 */
    mtc0    $zero, $2               /* EntryLo0 = 0 (V=0) */
    mtc0    $zero, $3               /* EntryLo1 = 0 (V=0) */
.Ltlb_clr_lp:
    mtc0    $t8, $0                 /* Index */
    mtc0    $t7, $10                /* EntryHi = 0x8000_0000 + i*0x2000 */
    nop
    tlbwi
    addiu   $t7, $t7, 0x2000
    addiu   $t8, $t8, 1
    bne     $t8, $t9, .Ltlb_clr_lp
    nop
    jr      $ra
    nop

.Lpi_wait_idle:
    load32  $t8, 0xA4600010
    load32  $t9, 0x00100000
.Lpi_wait_lp:
    lw      $t7, 0($t8)
    andi    $t7, $t7, 0x0003
    beq     $t7, $zero, .Lpi_wait_done
    nop
    addiu   $t9, $t9, -1
    bne     $t9, $zero, .Lpi_wait_lp
    nop
.Lpi_wait_done:
    jr      $ra
    nop

.Lsp_wait_halt:
    load32  $t8, 0xA4040010
    load32  $t9, 0x00100000
.Lsp_wait_lp:
    lw      $t7, 0($t8)
    andi    $t7, $t7, 0x0001        /* HALT bit */
    bne     $t7, $zero, .Lsp_wait_done
    nop
    addiu   $t9, $t9, -1
    bne     $t9, $zero, .Lsp_wait_lp
    nop
.Lsp_wait_done:
    jr      $ra
    nop

/* =========================================================================
 * Local 3-vector exception trampoline & handler (uses ONLY $k0, $k1, ExcDiag)
 * ========================================================================= */
    .balign 4
.Ltb7_trampoline:
    j       .Ltb7_handler
    ori     $k0, $zero, 2           /* 0x8000_0000: TLB Refill */
    ori     $k0, $zero, 3           /* 0x8000_0080: XTLB Refill */
    ori     $k0, $zero, 1           /* 0x8000_0180: General Exception */

.Ltb7_handler:
    lui     $k1, 0xA03F
    ori     $k1, $k1, 0xE800
    sw      $k0, 0x24($k1)          /* scratch_vec */
    lw      $k0, 0x00($k1)          /* exc_count */
    bne     $k0, $zero, .Ltb7_second
    nop

    /* First fault */
    lw      $k0, 0x24($k1)
    sw      $k0, 0x0C($k1)          /* first_vec */
    mfc0    $k0, $13
    sw      $k0, 0x10($k1)          /* first_cause */
    mfc0    $k0, $14
    sw      $k0, 0x14($k1)          /* first_epc */
    mfc0    $k0, $8
    sw      $k0, 0x18($k1)          /* first_badvaddr */
    mfc0    $k0, $12
    sw      $k0, 0x20($k1)          /* first_status */
    b       .Ltb7_inc
    nop

.Ltb7_second:
    /* Record second fault vec & cause */
    lw      $k0, 0x24($k1)
    sw      $k0, 0x28($k1)          /* second_vec */
    mfc0    $k0, $13
    sw      $k0, 0x2C($k1)          /* second_cause */

.Ltb7_inc:
    lw      $k0, 0x00($k1)
    addiu   $k0, $k0, 1
    sw      $k0, 0x00($k1)

    /* Check handler_flags (0x40($k1)) */
    lw      $k0, 0x40($k1)
    andi    $k0, $k0, 0x0002        /* Flag bit 1: 2-stage TLB Refill -> V=0 */
    beq     $k0, $zero, .Ltb7_chk_user
    nop
    lw      $k0, 0x00($k1)          /* exc_count == 1? */
    addiu   $k0, $k0, -1
    bne     $k0, $zero, .Ltb7_chk_user
    nop
    lw      $k0, 0x0C($k1)          /* first_vec == 2 (TLB Refill)? */
    addiu   $k0, $k0, -2
    bne     $k0, $zero, .Ltb7_chk_user
    nop
    /* Install V=0 entry at slot 0 for 0x0002_0000 and retry same EPC! */
    mtc0    $zero, $0               /* Index = 0 */
    mtc0    $zero, $5               /* PageMask = 0 */
    lui     $k0, 0x0002
    mtc0    $k0, $10                /* EntryHi = 0x0002_0000 */
    mtc0    $zero, $2               /* EntryLo0 = 0 (V=0) */
    mtc0    $zero, $3               /* EntryLo1 = 0 (V=0) */
    nop
    tlbwi
    nop
    nop
    eret
    nop

.Ltb7_chk_user:
    lw      $k0, 0x40($k1)
    andi    $k0, $k0, 0x0001        /* Flag bit 0: clear KSU & RE before ERET */
    beq     $k0, $zero, .Ltb7_recover
    nop
    mfc0    $k0, $12                /* Status */
    lui     $k1, 0xFDFF             /* ~0x0200_0000 (clear RE) */
    ori     $k1, $k1, 0xFFE7        /* ~0x0000_0018 (clear KSU) */
    and     $k0, $k0, $k1
    mtc0    $k0, $12
    nop
    nop
    lui     $k1, 0xA03F
    ori     $k1, $k1, 0xE800

.Ltb7_recover:
    lw      $k0, 0x08($k1)          /* recovery_pc */
    bne     $k0, $zero, .Ltb7_eret
    nop
    dmfc0   $k0, $14
    daddiu  $k0, $k0, 4
.Ltb7_eret:
    dmtc0   $k0, $14
    nop
    nop
    nop
    eret
    nop
probe_tiebreak7_end:
