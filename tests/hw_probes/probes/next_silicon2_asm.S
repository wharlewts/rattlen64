/*
 * Handwritten MIPS III Wave-2 physical-N64-confirmed regression kernel
 * (`next_silicon2`, Preflight 4599, Case IDs 4500-4511, 72 words total).
 *
 * Covers the 72 deterministic architectural checks verified 6/6 on physical
 * N64 silicon across paired normal and silent warm captures (see
 * docs/validation/wave2-silicon-tiebreak.md). Case ID mapping from the
 * raw 87-word Wave 2 tie-breaker (`next_tiebreak2`):
 *   - 4599 (1)  <- 4599: Preflight magic "SI02" (0x53493032)
 *   - 4500 (4)  <- 4500: RSP BREAK with INT_ON_BREAK=1 when BROKE=0 and BROKE=1
 *   - 4501 (6)  <- 4501: RSP SINGLE_STEP across taken J 0x040 & JALR 0x040 delay slots
 *   - 4502 (4)  <- 4503: TLB large PageMask (16KB/64KB) unaligned low PFN data reads
 *                        (omits raw LL->MFC0 hazard rows)
 *   - 4503 (5)  <- 4504: TLB OOB Index=0x25 readback & TLBWI preserves slot 5,
 *                        Wired=33 Random>=32, Wired=33/48 TLBWR->TLBP miss
 *                        (omits OOB TLBR undefined CAM row 0x77ffe0bf)
 *   - 4504 (6)  <- 4505: Invalid COP0 sub-ops (rs=3, 7, RFE) in User/Sup (CU0=0) -> CpU(11)
 *   - 4505 (8)  <- 4506: Uncached SWL/SWR/SDL/SDR to SP DMEM 0xA400_0840
 *   - 4506 (4)  <- 4507: Cart ROM 0xB000_0000 LL->SC/SC/LL->SCD/SCD rt updates (1,0,1,0)
 *   - 4507 (6)  <- 4508: DPC_STATUS simultaneous CLR+SET (0x03, 0x0C, 0x30) masked & 0x07
 *   - 4508 (8)  <- 4509: PI_RD_LEN unaligned PI_DRAM_ADDR & 2 KiB row crossing -> 0x13E0_xxxx
 *   - 4509 (4)  <- 4510: AI_STATUS masked & 0xC3100001 + VI_CTRL bit-16 & 0x0001FFFC mask
 *   - 4510 (6)  <- 4512: MI_MODE repeat count without SET_REPEAT & 0x0180/0x0600/0x3000 NO-OP
 *   - 4511 (10) <- 4513: Unaligned CACHE (AdEL), Status.ERL=1 KUSEG direct, Config.K0=2
 *                        KSEG0 uncached, User CU0=0 CACHE (CpU=11), User 32-bit DMFC0 (RI=10)
 *
 * Excluded open hardware discoveries (documented in wave2-silicon-tiebreak.md):
 *   - next_tiebreak2 4502 (RSP MTC0 c4 CLEAR_SSTEP/SET_SSTEP BROKE interaction)
 *   - next_tiebreak2 4511 (RDP backward/partial command wedge)
 *
 * Safety invariants:
 *   - Bounded poll loops on all SP / PI / DP waits (never infinite spin).
 *   - Zero duplicate TLB mappings; unmaps all 32 TLB slots cleanly.
 *   - Zero live Joybus commands (PIF untouched).
 *   - All PI_RD_LEN writes target ONLY safe Cart scratch 0x13E0_0000..0x13E0_FFFF.
 *   - Never flips Config.BE = 0 (BE remains 1 throughout).
 *   - Restores MI_MODE (0x1280), VI_CTRL, AI_CONTROL (0), DPC_STATUS (0x15),
 *     SP_STATUS (0x2AAE), Status, Config, FCSR, and all 3 exception vectors
 *     (0x8000_0000 / 0x0080 / 0x0180 + cache sync) before returning.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_silicon2
    .globl probe_silicon2_end

    .macro save32 reg
    sw      \reg, 0($a0)
    addiu   $a0, $a0, 4
    .endm

    .macro load32 reg, val
    lui     \reg, ((\val >> 16) & 0xffff)
    ori     \reg, \reg, (\val & 0xffff)
    .endm

    .macro load64 dst, hi, lo
    load32  \dst, \hi
    dsll32  \dst, \dst, 0
    load32  $t8, \lo
    dsll32  $t8, $t8, 0
    dsrl32  $t8, $t8, 0
    or      \dst, \dst, $t8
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
    .macro diag_arm rec_lbl, hflags=0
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
    ori     $t8, $zero, \hflags
    sw      $t8, 0x40($s7)          /* handler_flags */
    .endm

    .macro diag_disarm
    sw      $zero, 0x08($s7)
    sw      $zero, 0x40($s7)
    .endm

    /* Pack (exc_count << 16) | (vec << 8) | ((cause >> 2) & 0x1F) */
    .macro pack_exc_code dst
    lw      \dst, 0x00($s7)
    lw      $t8, 0x0C($s7)
    lw      $t9, 0x10($s7)
    sll     \dst, \dst, 16
    sll     $t8, $t8, 8
    srl     $t9, $t9, 2
    andi    $t9, $t9, 0x001F
    or      \dst, \dst, $t8
    or      \dst, \dst, $t9
    .endm

    /* Force LLBit = 0 via clean ERET */
    .macro clear_llbit lbl
    diag_arm \lbl, 0
    syscall 0
    nop
\lbl:
    diag_disarm
    .endm

/* =========================================================================
 * Entry: void probe_silicon2(uint32_t out[72]);
 * ========================================================================= */
probe_silicon2:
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

    /* Save original Status ($12), Config ($16), and 3 exception vector pairs */
    mfc0    $t0, $12
    mfc0    $t1, $16
    nop
    sw      $t0, 36($sp)
    sw      $t1, 40($sp)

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

    /* Install local 3-vector exception trampoline */
    la      $t3, .Ls2_trampoline
    lw      $t8, 0($t3)             /* j .Ls2_handler */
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

    /* Clean architectural baseline: CU0=1, CU1=1, FR=1, KSU=0, EXL=0, ERL=0, IE=0 */
    lui     $s7, 0xA03F
    ori     $s7, $s7, 0xE800
    lui     $t0, 0x3400
    mtc0    $t0, $12
    sw      $t0, 0x48($s7)          /* saved_kernel_status */
    sw      $zero, 0x40($s7)        /* handler_flags = 0 */
    ctc1    $zero, $31
    nop
    nop
    nop

    /* =====================================================================
     * 4599 (1) [tiebreak2 4599]: Preflight magic "SI02" = 0x53493032
     * ===================================================================== */
    load32  $t0, 0x53493032
    save32  $t0

    /* =====================================================================
     * 4500 (4) [tiebreak2 4500]: RSP BREAK with INT_ON_BREAK=1 when BROKE=0/1
     * ===================================================================== */
    lui     $s0, 0xA404             /* SP_STATUS = 0x10($s0), SP_DMA_BUSY = 0x18($s0) */
    lui     $s1, 0xA400             /* DMEM = 0x0000($s1), IMEM = 0x1000($s1) */
    lui     $s2, 0xA408             /* SP_PC = 0x00($s2) */
    lui     $s3, 0xA430             /* MI_INTR = 0x08($s3) */

    bal     .Lrsp_clean
    nop
    sw      $zero, 0x1000($s1)      /* IMEM[0] = NOP */
    ori     $t0, $zero, 0x000D
    sw      $t0, 0x1004($s1)        /* IMEM[1] = BREAK */

    /* Run 1: BROKE=0 -> BREAK sets BROKE=1, IOB=1 raises MI_INTR_SP=1 */
    ori     $t0, $zero, 0x0108      /* SET_IOB | CLEAR_INTR */
    sw      $t0, 0x10($s0)
    sw      $zero, 0x00($s2)        /* SP_PC = 0 */
    ori     $t0, $zero, 0x0005      /* CLEAR_HALT | CLEAR_BROKE */
    sw      $t0, 0x10($s0)
    bal     .Lrsp_wait_halt
    nop
    lw      $t1, 0x10($s0)
    andi    $t1, $t1, 0xFFFF
    lw      $t2, 0x08($s3)
    andi    $t2, $t2, 1
    save32  $t1
    save32  $t2

    /* Run 2: BROKE already 1 -> CLEAR_INTR, CLEAR_HALT only -> BREAK */
    ori     $t0, $zero, 0x0008      /* CLEAR_INTR only */
    sw      $t0, 0x10($s0)
    sw      $zero, 0x00($s2)        /* SP_PC = 0 */
    ori     $t0, $zero, 0x0001      /* CLEAR_HALT only */
    sw      $t0, 0x10($s0)
    bal     .Lrsp_wait_halt
    nop
    lw      $t1, 0x10($s0)
    andi    $t1, $t1, 0xFFFF
    lw      $t2, 0x08($s3)
    andi    $t2, $t2, 1
    save32  $t1
    save32  $t2

    ori     $t0, $zero, 0x2AAE
    sw      $t0, 0x10($s0)

    /* =====================================================================
     * 4501 (6) [tiebreak2 4501]: SP_STATUS.SINGLE_STEP across J 0x040 & JALR
     * ===================================================================== */
    /* Subtest A: J 0x040 */
    bal     .Lrsp_clean
    nop
    load32  $t0, 0x08000010         /* j 0x040 */
    sw      $t0, 0x1000($s1)
    load32  $t0, 0x34011111         /* ori $1, $0, 0x1111 (delay slot) */
    sw      $t0, 0x1004($s1)
    load32  $t0, 0x3402BAD0         /* ori $2, $0, 0xBAD0 (fall-through) */
    sw      $t0, 0x1008($s1)
    load32  $t0, 0xAC020600         /* sw $2, 0x600($0) */
    sw      $t0, 0x100C($s1)
    ori     $t0, $zero, 0x000D      /* break */
    sw      $t0, 0x1010($s1)
    load32  $t0, 0x3402600D         /* 0x040: ori $2, $0, 0x600D */
    sw      $t0, 0x1040($s1)
    load32  $t0, 0xAC010600         /* sw $1, 0x600($0) */
    sw      $t0, 0x1044($s1)
    load32  $t0, 0xAC020604         /* sw $2, 0x604($0) */
    sw      $t0, 0x1048($s1)
    ori     $t0, $zero, 0x000D      /* break */
    sw      $t0, 0x104C($s1)

    sw      $zero, 0x00($s2)
    ori     $t0, $zero, 0x0040      /* SET_SSTEP */
    sw      $t0, 0x10($s0)

    /* Step 0: J 0x040 */
    ori     $t0, $zero, 0x0001
    sw      $t0, 0x10($s0)
    bal     .Lrsp_wait_halt
    nop
    lw      $t1, 0x00($s2)          /* SP_PC after step 0 (0x004) */
    save32  $t1

    /* Step 1: delay slot ori $1, 0x1111 */
    ori     $t0, $zero, 0x0001
    sw      $t0, 0x10($s0)
    bal     .Lrsp_wait_halt
    nop
    lw      $t1, 0x00($s2)          /* SP_PC after step 1 (0x040) */
    save32  $t1

    /* Steps 2..5: finish execution */
    ori     $s4, $zero, 4
.L4501_a_lp:
    ori     $t0, $zero, 0x0001
    sw      $t0, 0x10($s0)
    bal     .Lrsp_wait_halt
    nop
    addiu   $s4, $s4, -1
    bne     $s4, $zero, .L4501_a_lp
    nop

    lw      $t1, 0x0600($s1)        /* DMEM[0x600] = r1 (0x1111) */
    lw      $t2, 0x0604($s1)        /* DMEM[0x604] = r2 (0x600D) */
    save32  $t1
    save32  $t2

    /* Subtest B: JALR $31, $3 -> 0x040 */
    bal     .Lrsp_clean
    nop
    load32  $t0, 0x34030040         /* 0x00: ori $3, $0, 0x0040 */
    sw      $t0, 0x1000($s1)
    load32  $t0, 0x0060F809         /* 0x04: jalr $31, $3 */
    sw      $t0, 0x1004($s1)
    load32  $t0, 0x34040044         /* 0x08: ori $4, $0, 0x0044 (delay slot) */
    sw      $t0, 0x1008($s1)
    load32  $t0, 0xAC000600         /* 0x0C: sw $0, 0x600($0) (fall-through) */
    sw      $t0, 0x100C($s1)
    ori     $t0, $zero, 0x000D      /* 0x10: break */
    sw      $t0, 0x1010($s1)
    load32  $t0, 0xAC1F0600         /* 0x40: sw $31, 0x600($0) */
    sw      $t0, 0x1040($s1)
    load32  $t0, 0xAC040604         /* 0x44: sw $4, 0x604($0) */
    sw      $t0, 0x1044($s1)
    ori     $t0, $zero, 0x000D      /* 0x48: break */
    sw      $t0, 0x1048($s1)

    sw      $zero, 0x00($s2)
    ori     $t0, $zero, 0x0040      /* SET_SSTEP */
    sw      $t0, 0x10($s0)

    /* Steps 0, 1, 2: ori -> jalr -> delay slot */
    ori     $s4, $zero, 3
.L4501_b_lp1:
    ori     $t0, $zero, 0x0001
    sw      $t0, 0x10($s0)
    bal     .Lrsp_wait_halt
    nop
    addiu   $s4, $s4, -1
    bne     $s4, $zero, .L4501_b_lp1
    nop
    lw      $t1, 0x00($s2)          /* SP_PC after step 2 (0x040) */
    save32  $t1

    /* Steps 3..5: finish execution */
    ori     $s4, $zero, 3
.L4501_b_lp2:
    ori     $t0, $zero, 0x0001
    sw      $t0, 0x10($s0)
    bal     .Lrsp_wait_halt
    nop
    addiu   $s4, $s4, -1
    bne     $s4, $zero, .L4501_b_lp2
    nop
    lw      $t1, 0x0600($s1)        /* r31 (0x000C) */
    lw      $t2, 0x0604($s1)        /* r4  (0x0044) */
    sll     $t1, $t1, 16
    andi    $t2, $t2, 0xFFFF
    or      $t1, $t1, $t2
    save32  $t1

    ori     $t0, $zero, 0x2AAE
    sw      $t0, 0x10($s0)

    /* =====================================================================
     * 4502 (4) [tiebreak2 4503]: TLB large PageMask unaligned low PFN bits
     * 16KB (0x6000) PFN=0x251 & 64KB (0x1E000) PFN=0x255 data reads (MASK)
     * ===================================================================== */
    bal     .Ltlb_unmap_all
    nop

    /* Seed 16 consecutive 4KB scratch pages 0xA025_0000..0xA025_F000 */
    lui     $s0, 0xA025
    or      $t1, $zero, $zero
    ori     $t2, $zero, 16
    load32  $t3, 0xAA000000
    load32  $t4, 0xBB000000
.L4502_seed:
    sw      $t3, 0x0100($s0)
    sw      $t4, 0x0200($s0)
    addiu   $t3, $t3, 0x1111
    addiu   $t4, $t4, 0x1111
    addiu   $s0, $s0, 0x1000
    addiu   $t1, $t1, 1
    bne     $t1, $t2, .L4502_seed
    nop

    /* Slot 0: 16KB PageMask=0x6000, VPN=0x1100_0000, Lo0=PFN 0x251 (C=2), Lo1=PFN 0x253 */
    mtc0    $zero, $0
    ori     $t8, $zero, 0x6000
    mtc0    $t8, $5
    load64  $t8, 0x00000000, 0x11000000
    dmtc0   $t8, $10
    ori     $t8, $zero, 0x9457      /* (0x251 << 6) | 0x17 */
    mtc0    $t8, $2
    ori     $t8, $zero, 0x94D7      /* (0x253 << 6) | 0x17 */
    mtc0    $t8, $3
    nop
    nop
    nop
    tlbwi
    nop
    nop
    nop

    /* Probe 1: 0x1100_0100 (+0x0100 -> 0xAA000000) */
    load32  $s0, 0x11000100
    lw      $t1, 0($s0)
    save32  $t1

    /* Probe 2: 0x1100_1100 (+0x1100 -> 0xAA001111) */
    load32  $s0, 0x11001100
    lw      $t1, 0($s0)
    save32  $t1

    /* Slot 1: 64KB PageMask=0x1E000, VPN=0x1102_0000, Lo0=PFN 0x252, Lo1=PFN 0x255 */
    ori     $t8, $zero, 1
    mtc0    $t8, $0
    load32  $t8, 0x0001E000
    mtc0    $t8, $5
    load64  $t8, 0x00000000, 0x11020000
    dmtc0   $t8, $10
    ori     $t8, $zero, 0x9497      /* (0x252 << 6) | 0x17 */
    mtc0    $t8, $2
    ori     $t8, $zero, 0x9557      /* (0x255 << 6) | 0x17 */
    mtc0    $t8, $3
    nop
    nop
    nop
    tlbwi
    nop
    nop
    nop

    /* Probe 3: 0x1103_5200 (odd page +0x5200 -> 0xBB005555) */
    load32  $s0, 0x11035200
    lw      $t1, 0($s0)
    save32  $t1

    /* Probe 4: 0x1103_1200 (odd page +0x1200 -> 0xBB001111) */
    load32  $s0, 0x11031200
    lw      $t1, 0($s0)
    save32  $t1

    bal     .Ltlb_unmap_all
    nop

    /* =====================================================================
     * 4503 (5) [tiebreak2 4504]: TLB OOB Index=0x25 (readback & TLBWI) &
     * Wired=33,48 (Random>=32 & TLBWR->TLBP miss; OOB TLBR CAM row omitted)
     * ===================================================================== */
    /* Seed slot 5 with sentinel EntryHi=0x1050_0055 */
    ori     $t8, $zero, 5
    mtc0    $t8, $0
    ori     $t8, $zero, 0x6000
    mtc0    $t8, $5
    load64  $t8, 0x00000000, 0x10500055
    dmtc0   $t8, $10
    ori     $t8, $zero, 0x9156
    mtc0    $t8, $2
    mtc0    $zero, $3
    nop
    nop
    nop
    tlbwi
    nop
    nop
    nop

    /* 1. OOB Index = 0x25 readback */
    ori     $t8, $zero, 0x0025
    mtc0    $t8, $0
    nop
    nop
    mfc0    $t1, $0                 /* Index readback (0x25) */
    save32  $t1

    /* 2. TLBWI with OOB Index = 0x25 -> slot 5 preserved (0x1050_0055) */
    ori     $t8, $zero, 0x0025
    mtc0    $t8, $0
    mtc0    $zero, $5
    load64  $t8, 0x00000000, 0x10600066
    dmtc0   $t8, $10
    ori     $t8, $zero, 0x9196
    mtc0    $t8, $2
    mtc0    $zero, $3
    nop
    nop
    tlbwi
    nop
    nop
    ori     $t8, $zero, 5
    mtc0    $t8, $0
    nop
    nop
    tlbr
    nop
    nop
    mfc0    $t1, $10                /* slot 5 EntryHi (0x1050_0055) */
    save32  $t1

    /* 3. Wired = 33 (0x21): Wired readback + Random >= 32 observation */
    ori     $t8, $zero, 0x0021
    mtc0    $t8, $6
    nop
    nop
    nop
    mfc0    $t1, $6
    or      $s0, $zero, $zero
    ori     $t3, $zero, 80
.L4503_rnd_lp:
    mfc0    $t4, $1
    sltiu   $t8, $t4, 32
    xori    $t8, $t8, 1
    or      $s0, $s0, $t8
    addiu   $t3, $t3, -1
    bne     $t3, $zero, .L4503_rnd_lp
    nop
    mtc0    $zero, $6
    sll     $s0, $s0, 16
    or      $t1, $t1, $s0           /* (saw_ge32 << 16) | Wired_rb */
    save32  $t1

    /* 4. Wired = 33 -> TLBWR -> TLBP P-bit (1 = miss) */
    bal     .Ltlb_unmap_all
    nop
    ori     $a1, $zero, 0x0021
    bal     .Ltlbwr_oob_probe
    nop
    save32  $v0

    /* 5. Wired = 48 -> TLBWR -> TLBP P-bit (1 = miss) */
    bal     .Ltlb_unmap_all
    nop
    ori     $a1, $zero, 0x0030
    bal     .Ltlbwr_oob_probe
    nop
    save32  $v0

    bal     .Ltlb_unmap_all
    nop

    /* =====================================================================
     * 4504 (6) [tiebreak2 4505]: Invalid COP0 sub-opcodes (rs=3, rs=7, RFE)
     * in User (KSU=2, CU0=0) & Supervisor (KSU=1, CU0=0) -> CpU (11)
     * ===================================================================== */
    /* Map KUSEG code page 0x0005_0000 -> phys 0x0025_0000 (uncached C=2, D=1, V=1, G=1) */
    ori     $t8, $zero, 31
    mtc0    $t8, $0
    mtc0    $zero, $5
    load64  $t8, 0x00000000, 0x00050000
    dmtc0   $t8, $10
    ori     $t8, $zero, 0x9417      /* (0x250 << 6) | 0x17 */
    mtc0    $t8, $2
    ori     $t8, $zero, 0x9457      /* (0x251 << 6) | 0x17 */
    mtc0    $t8, $3
    nop
    nop
    nop
    tlbwi
    nop
    nop
    nop

    /* User mode (CU1=1, CU0=0, KSU=2, EXL=1 => 0x2000_0012) */
    load32  $a2, 0x20000012
    load32  $a1, 0x40600000         /* COP0 rs=3 */
    bal     .Lrun_priv_insn
    nop
    save32  $v0
    load32  $a1, 0x40E00000         /* COP0 rs=7 */
    bal     .Lrun_priv_insn
    nop
    save32  $v0
    load32  $a1, 0x42000010         /* COP0 RFE (funct=0x10) */
    bal     .Lrun_priv_insn
    nop
    save32  $v0

    /* Supervisor mode (CU1=1, CU0=0, KSU=1, EXL=1 => 0x2000_000A) */
    load32  $a2, 0x2000000A
    load32  $a1, 0x40600000         /* COP0 rs=3 */
    bal     .Lrun_priv_insn
    nop
    save32  $v0
    load32  $a1, 0x40E00000         /* COP0 rs=7 */
    bal     .Lrun_priv_insn
    nop
    save32  $v0
    load32  $a1, 0x42000010         /* COP0 RFE (funct=0x10) */
    bal     .Lrun_priv_insn
    nop
    save32  $v0

    bal     .Ltlb_unmap_all
    nop

    /* =====================================================================
     * 4505 (8) [tiebreak2 4506]: Uncached SWL/SWR/SDL/SDR to SP DMEM 0xA400_0840
     * ===================================================================== */
    load32  $s0, 0xA4000840
    load32  $s1, 0xA0A1A2A3
    load32  $s2, 0xA4A5A6A7
    load64  $t2, 0x11223344, 0x55667788

    /* swl +1 -> 0x44556677, 0xA4A5A6A7 */
    sw      $s1, 0($s0)
    sw      $s2, 4($s0)
    swl     $t2, 1($s0)
    lw      $t3, 0($s0)
    lw      $t4, 4($s0)
    save32  $t3
    save32  $t4

    /* swr +0 -> 0x88000000, 0xA4A5A6A7 */
    sw      $s1, 0($s0)
    sw      $s2, 4($s0)
    swr     $t2, 0($s0)
    lw      $t3, 0($s0)
    lw      $t4, 4($s0)
    save32  $t3
    save32  $t4

    /* sdl +1 -> 0x00112233, 0x44556677 */
    sw      $s1, 0($s0)
    sw      $s2, 4($s0)
    sdl     $t2, 1($s0)
    lw      $t3, 0($s0)
    lw      $t4, 4($s0)
    save32  $t3
    save32  $t4

    /* sdr +4 -> 0x44556677, 0x88000000 */
    sw      $s1, 0($s0)
    sw      $s2, 4($s0)
    sdr     $t2, 4($s0)
    lw      $t3, 0($s0)
    lw      $t4, 4($s0)
    save32  $t3
    save32  $t4

    sw      $zero, 0($s0)
    sw      $zero, 4($s0)

    /* =====================================================================
     * 4506 (4) [tiebreak2 4507]: LL/SC & LL/SCD targeting Cart ROM 0xB000_0000
     * Safe 32-bit LW/LL + original ROM header words as store operand.
     * ===================================================================== */
    lui     $s0, 0xA460             /* PI base for bounded idle waits */
    lui     $s1, 0xB000             /* Cart ROM header */
    bal     .Lpi_wait_idle
    nop
    lw      $s2, 0($s1)             /* 0x8037_1240 */
    lw      $t0, 4($s1)             /* 0x0000_000F */
    dsll32  $s3, $s2, 0
    dsll32  $t0, $t0, 0
    dsrl32  $t0, $t0, 0
    or      $s3, $s3, $t0           /* 0x8037_1240_0000_000F */

    /* 1. LL -> SC (LLBit=1 -> rt=1) */
    ll      $t5, 0($s1)
    or      $t2, $s2, $zero
    sc      $t2, 0($s1)
    bal     .Lpi_wait_idle
    nop
    save32  $t2

    /* 2. clear LLBit -> SC (LLBit=0 -> rt=0) */
    clear_llbit .L4506_clr1
    or      $t2, $s2, $zero
    sc      $t2, 0($s1)
    bal     .Lpi_wait_idle
    nop
    save32  $t2

    /* 3. LL (32-bit) -> SCD (LLBit=1 -> rt=1) */
    ll      $t5, 0($s1)
    or      $t2, $s3, $zero
    scd     $t2, 0($s1)
    bal     .Lpi_wait_idle
    nop
    save32  $t2

    /* 4. clear LLBit -> SCD (LLBit=0 -> rt=0) */
    clear_llbit .L4506_clr2
    or      $t2, $s3, $zero
    scd     $t2, 0($s1)
    bal     .Lpi_wait_idle
    nop
    save32  $t2

    ori     $t0, $zero, 2
    sw      $t0, 0x10($s0)          /* ack PI_STATUS */

    /* =====================================================================
     * 4507 (6) [tiebreak2 4508]: DPC_STATUS simultaneous CLR+SET
     * (0x03, 0x0C, 0x30) from init=0 and init=1, masked & 0x0007 (6/6 det.)
     * ===================================================================== */
    lui     $s0, 0xA410             /* DPC base */
    lui     $s1, 0xA430             /* MI base */
    bal     .Ldp_drain_sync_full
    nop
    ori     $t0, $zero, 0x03D5      /* clear all control & counter bits */
    sw      $t0, 0x0C($s0)

    /* Init=0 (0x15) -> 0x03 (XBUS) */
    ori     $t0, $zero, 0x0015
    sw      $t0, 0x0C($s0)
    ori     $t0, $zero, 0x0003
    sw      $t0, 0x0C($s0)
    lw      $t1, 0x0C($s0)
    andi    $t1, $t1, 0x0007
    save32  $t1

    /* Init=0 (0x15) -> 0x0C (FREEZE) */
    ori     $t0, $zero, 0x0015
    sw      $t0, 0x0C($s0)
    ori     $t0, $zero, 0x000C
    sw      $t0, 0x0C($s0)
    lw      $t1, 0x0C($s0)
    andi    $t1, $t1, 0x0007
    save32  $t1

    /* Init=0 (0x15) -> 0x30 (FLUSH) */
    ori     $t0, $zero, 0x0015
    sw      $t0, 0x0C($s0)
    ori     $t0, $zero, 0x0030
    sw      $t0, 0x0C($s0)
    lw      $t1, 0x0C($s0)
    andi    $t1, $t1, 0x0007
    save32  $t1

    /* Init XBUS=1 (0x16) -> 0x03 */
    ori     $t0, $zero, 0x0016
    sw      $t0, 0x0C($s0)
    ori     $t0, $zero, 0x0003
    sw      $t0, 0x0C($s0)
    lw      $t1, 0x0C($s0)
    andi    $t1, $t1, 0x0007
    save32  $t1

    /* Init FREEZE=1 (0x19) -> 0x0C */
    ori     $t0, $zero, 0x0019
    sw      $t0, 0x0C($s0)
    ori     $t0, $zero, 0x000C
    sw      $t0, 0x0C($s0)
    lw      $t1, 0x0C($s0)
    andi    $t1, $t1, 0x0007
    save32  $t1

    /* Init FLUSH=1 (0x25) -> 0x30 */
    ori     $t0, $zero, 0x0025
    sw      $t0, 0x0C($s0)
    ori     $t0, $zero, 0x0030
    sw      $t0, 0x0C($s0)
    lw      $t1, 0x0C($s0)
    andi    $t1, $t1, 0x0007
    save32  $t1

    ori     $t0, $zero, 0x0015      /* clear XBUS | FREEZE | FLUSH */
    sw      $t0, 0x0C($s0)

    /* =====================================================================
     * 4508 (8) [tiebreak2 4509]: PI_RD_LEN unaligned PI_DRAM_ADDR & 2 KiB
     * row crossing -> safe Cart scratch 0x13E0_xxxx
     * ===================================================================== */
    lui     $s0, 0xA460
    load32  $a1, 0x00220103
    load32  $a2, 0x13E00140
    ori     $a3, $zero, 5
    bal     .Lpi_rd_probe
    nop
    load32  $a1, 0x00220105
    load32  $a2, 0x13E00180
    ori     $a3, $zero, 3
    bal     .Lpi_rd_probe
    nop
    load32  $a1, 0x002207F7
    load32  $a2, 0x13E01000
    ori     $a3, $zero, 1
    bal     .Lpi_rd_probe
    nop
    load32  $a1, 0x002207F9
    load32  $a2, 0x13E01040
    ori     $a3, $zero, 9
    bal     .Lpi_rd_probe
    nop

    /* =====================================================================
     * 4509 (4) [tiebreak2 4510]: AI_STATUS (& 0xC3100001, excluding unmodeled
     * DAC WC bit 19) & VI_CTRL bit-16 dedither / 0x0001FFFC mask
     * ===================================================================== */
    lui     $s0, 0xA450             /* AI base */
    load32  $s2, 0xC3100001         /* architectural AI_STATUS mask */
    sw      $zero, 0x08($s0)        /* AI_CONTROL = 0 */
    sw      $zero, 0x0C($s0)        /* ack AI_STATUS */
    lw      $t1, 0x0C($s0)          /* AI_STATUS with AI_CONTROL=0 */
    and     $t1, $t1, $s2
    save32  $t1
    ori     $t0, $zero, 1
    sw      $t0, 0x08($s0)          /* AI_CONTROL = 1 */
    lw      $t1, 0x0C($s0)          /* AI_STATUS with AI_CONTROL=1 */
    sw      $zero, 0x08($s0)        /* IMMEDIATELY restore AI_CONTROL = 0 */
    and     $t1, $t1, $s2
    save32  $t1

    lui     $s0, 0xA440             /* VI base */
    lw      $s1, 0x00($s0)          /* save original VI_CTRL */
    lui     $t0, 0x0001             /* 0x0001_0000: bit 16 only, type=0 blank */
    sw      $t0, 0x00($s0)
    lw      $t1, 0x00($s0)
    sw      $s1, 0x00($s0)          /* restore */
    save32  $t1
    load32  $t0, 0x0003FFFC         /* bits[17:2]=1, type=0 blank */
    sw      $t0, 0x00($s0)
    lw      $t1, 0x00($s0)
    sw      $s1, 0x00($s0)          /* restore VI_CTRL */
    save32  $t1

    /* =====================================================================
     * 4510 (6) [tiebreak2 4512]: MI_MODE repeat count[6:0] without SET_REPEAT
     * & simultaneous 0x180 (REPEAT), 0x600 (EBUS), 0x3000 (UPPER) NO-OP
     * ===================================================================== */
    lui     $s0, 0xA430             /* MI base */
    /* Pre-warm .Lmi_safe_step I-cache line with harmless NOP cmds */
    or      $a1, $zero, $zero
    or      $a2, $zero, $zero
    bal     .Lmi_safe_step
    nop

    /* [0] Repeat count without SET_REPEAT: 0x012A -> 0x0015 */
    ori     $a1, $zero, 0x012A
    ori     $a2, $zero, 0x0015
    bal     .Lmi_safe_step
    nop
    save32  $v1
    ori     $t0, $zero, 0x0100
    sw      $t0, 0x00($s0)
    ori     $t0, $zero, 0x1280
    sw      $t0, 0x00($s0)

    /* [1] REPEAT conflict 0x0180 from init=0 */
    or      $a1, $zero, $zero
    ori     $a2, $zero, 0x0180
    bal     .Lmi_safe_step
    nop
    save32  $v1

    /* [2] REPEAT conflict 0x0180 from init=1 (0x012A) */
    ori     $a1, $zero, 0x012A
    ori     $a2, $zero, 0x0180
    bal     .Lmi_safe_step
    nop
    save32  $v1
    ori     $t0, $zero, 0x0100
    sw      $t0, 0x00($s0)
    ori     $t0, $zero, 0x1280
    sw      $t0, 0x00($s0)

    /* [3] EBUS conflict 0x0600 from init=0 (0x0200) */
    ori     $a1, $zero, 0x0200
    ori     $a2, $zero, 0x0600
    bal     .Lmi_safe_step
    nop
    save32  $v1

    /* [4] EBUS conflict 0x0600 from init=1 (0x0400) */
    ori     $a1, $zero, 0x0400
    ori     $a2, $zero, 0x0600
    bal     .Lmi_safe_step
    nop
    save32  $v1

    /* [5] UPPER conflict 0x3000 packed: (post_from_0 << 16) | post_from_1 */
    ori     $a1, $zero, 0x1000
    ori     $a2, $zero, 0x3000
    bal     .Lmi_safe_step
    nop
    or      $s1, $v1, $zero
    ori     $a1, $zero, 0x2000
    ori     $a2, $zero, 0x3000
    bal     .Lmi_safe_step
    nop
    sll     $s1, $s1, 16
    andi    $v1, $v1, 0xFFFF
    or      $s1, $s1, $v1
    save32  $s1

    /* =====================================================================
     * 4511 (10) [tiebreak2 4513]: Unaligned CACHE (AdEL), Status.ERL=1 KUSEG
     * direct, Config.K0=2 uncached KSEG0, User CU0=0 CACHE (CpU=11), User
     * 32-bit DMFC0 (RI=10)
     * ===================================================================== */
    /* (a1) Unaligned cache 0x01, 1($s0) (Index_WB_Inv_D) */
    load32  $s0, 0x80260300
    load32  $s1, 0xA0260300
    load32  $t0, 0x11110001
    sw      $t0, 0($s1)             /* RDRAM uncached = 0x11110001 */
    mtc0    $zero, $28
    nop
    nop
    cache   0x09, 0($s0)            /* Index_Store_Tag_D (invalidate line) */
    nop
    nop
    load32  $t0, 0x55550011
    sw      $t0, 0($s0)             /* dirty D-cache line = 0x55550011 */
    diag_arm .L4511_a1, 1
    cache   0x01, 1($s0)
    nop
    nop
.L4511_a1:
    diag_disarm
    pack_exc_code $t1
    lw      $t2, 0($s1)             /* uncached RDRAM after op */
    mtc0    $zero, $28
    nop
    nop
    cache   0x09, 0($s0)            /* clean invalidate line */
    nop
    nop
    save32  $t1
    save32  $t2

    /* (a2) Unaligned cache 0x15, 2($s0) (Hit_WB_Inv_D) */
    load32  $t0, 0x11110002
    sw      $t0, 0($s1)
    mtc0    $zero, $28
    nop
    nop
    cache   0x09, 0($s0)
    nop
    nop
    load32  $t0, 0x55550022
    sw      $t0, 0($s0)
    diag_arm .L4511_a2, 1
    cache   0x15, 2($s0)
    nop
    nop
.L4511_a2:
    diag_disarm
    pack_exc_code $t1
    lw      $t2, 0($s1)
    mtc0    $zero, $28
    nop
    nop
    cache   0x09, 0($s0)
    nop
    nop
    save32  $t1
    save32  $t2

    /* (b) Status.ERL=1 KUSEG load 0x0024_6000 (immediately clear ERL=0!) */
    bal     .Ltlb_unmap_all
    nop
    load32  $t8, 0xA0246000
    load32  $t9, 0xCAFE1234
    sw      $t9, 0($t8)             /* physical RDRAM = 0xCAFE1234 */
    load32  $t8, 0x80246000
    load32  $t9, 0xDEAD9999
    sw      $t9, 0($t8)             /* dirty D-cache = 0xDEAD9999 */
    load64  $s0, 0x00000000, 0x00246000
    load32  $t0, 0x5A5A5A5A         /* sentinel if faulted */
    diag_arm .L4511_erl_rec, 1
    lw      $t8, 0x48($s7)          /* saved_kernel_status (0x3400_0000) */
    ori     $t8, $t8, 0x0004        /* set ERL=1 */
    mtc0    $t8, $12
    nop
    nop
    nop
    lw      $t0, 0($s0)             /* single test load under ERL=1 */
    nop
.L4511_erl_rec:
    lw      $t8, 0x48($s7)          /* IMMEDIATELY restore ERL=0! */
    mtc0    $t8, $12
    nop
    nop
    nop
    diag_disarm
    load32  $t8, 0x80246000
    mtc0    $zero, $28
    nop
    nop
    cache   0x09, 0($t8)
    nop
    nop
    pack_exc_code $t1
    save32  $t1
    save32  $t0

    /* (c) Config.K0=2 uncached KSEG0 store/load check (registers only while K0=2!) */
    load32  $s0, 0x80260600
    load32  $s1, 0xA0260600
    load32  $t0, 0xAA000002
    sw      $t0, 0($s1)
    mtc0    $zero, $28
    nop
    nop
    cache   0x09, 0($s0)            /* invalidate scratch D line first */
    nop
    nop
    mfc0    $s5, $16                /* save Config ($16) */
    nop
    nop
    or      $t8, $s5, $zero
    ori     $t8, $t8, 7
    xori    $t8, $t8, 7
    ori     $t8, $t8, 2             /* Config.K0 = 2 (uncached KSEG0) */
    mtc0    $t8, $16
    nop
    nop
    nop
    lw      $t1, 0($s0)             /* prime load */
    load32  $t0, 0xBB000002
    sw      $t0, 0($s1)             /* uncached store to RDRAM */
    lw      $t2, 0($s0)             /* 0xBB000002 (uncached) */
    load32  $t0, 0xCC000002
    sw      $t0, 0($s0)             /* store via KSEG0 */
    lw      $t3, 0($s1)             /* 0xCC000002 (uncached) */
    mtc0    $s5, $16                /* IMMEDIATELY restore Config.K0=3! */
    nop
    nop
    nop
    cache   0x15, 0($s0)            /* Hit_WB_Inv_D on test line */
    nop
    nop
    save32  $t2
    save32  $t3

    /* (d) CACHE in User mode CU0=0 & (e) DMFC0 $t0, $15 in 32-bit User mode UX=0, CU0=1 */
    ori     $t8, $zero, 31
    mtc0    $t8, $0
    mtc0    $zero, $5
    load64  $t8, 0x00000000, 0x00050000
    dmtc0   $t8, $10
    ori     $t8, $zero, 0x9417
    mtc0    $t8, $2
    ori     $t8, $zero, 0x9457
    mtc0    $t8, $3
    nop
    nop
    nop
    tlbwi
    nop
    nop
    nop

    mtc0    $zero, $0
    mtc0    $zero, $5
    load64  $t8, 0x00000000, 0x00060000
    dmtc0   $t8, $10
    ori     $t8, $zero, 0x9297      /* (0x24A << 6) | 0x17 */
    mtc0    $t8, $2
    mtc0    $zero, $3
    nop
    nop
    nop
    tlbwi
    nop
    nop
    nop

    /* (d) cache 0x19, 0($s0) (0xBE190000) in User mode CU0=0 (0x2000_0012) -> CpU=11 */
    lui     $s0, 0x0006
    load32  $a1, 0xBE190000
    load32  $a2, 0x20000012
    bal     .Lrun_priv_insn
    nop
    save32  $v0

    /* (e) dmfc0 $t0, $15 (0x40287800, PRId) in 32-bit User mode UX=0, CU0=1 (0x3000_0012) -> RI=10 */
    load32  $a1, 0x40287800
    load32  $a2, 0x30000012
    bal     .Lrun_priv_insn
    nop
    save32  $v0

    bal     .Ltlb_unmap_all
    nop

    /* =====================================================================
     * Full Clean Teardown (mandatory before n64p_finish() on real N64!)
     * ===================================================================== */
    ctc1    $zero, $31
    mtc0    $zero, $5               /* PageMask = 0 */
    mtc0    $zero, $6               /* Wired = 0 */
    mtc0    $zero, $0               /* Index = 0 */
    mtc0    $zero, $10              /* EntryHi = 0 */

    /* Restore MI_MODE, DPC_STATUS, AI_CONTROL, SP_STATUS, SI/PI/MI */
    lui     $t0, 0xA430
    ori     $t1, $zero, 0x1280
    sw      $t1, 0x00($t0)          /* MI_MODE clear repeat/ebus/upper */
    ori     $t1, $zero, 0x0555
    sw      $t1, 0x0C($t0)          /* MI_INTR_MASK clear all */
    lui     $t0, 0xA410
    ori     $t1, $zero, 0x0015
    sw      $t1, 0x0C($t0)          /* DPC_STATUS clear XBUS/FREEZE/FLUSH */
    lui     $t0, 0xA450
    sw      $zero, 0x08($t0)        /* AI_CONTROL = 0 */
    sw      $zero, 0x0C($t0)        /* ack AI_STATUS */
    lui     $t0, 0xA404
    ori     $t1, $zero, 0x2AAE
    sw      $t1, 0x10($t0)          /* SP_STATUS = SET_HALT | clear all */
    lui     $t0, 0xA480
    sw      $zero, 0x18($t0)        /* ack SI_STATUS */
    lui     $t0, 0xA460
    ori     $t1, $zero, 3
    sw      $t1, 0x10($t0)          /* PI_STATUS = RESET | CLR_INTR */

    /* Restore original Config & Status */
    lw      $t0, 40($sp)
    mtc0    $t0, $16
    lw      $t0, 36($sp)
    mtc0    $t0, $12
    nop
    nop
    nop

    /* Restore original 3 exception vectors & sync caches */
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

    /* Zero uncached ExcDiag (20 words) */
    or      $t0, $s7, $zero
    ori     $t1, $zero, 20
.Ls2_diag_clr:
    sw      $zero, 0($t0)
    addiu   $t0, $t0, 4
    addiu   $t1, $t1, -1
    bne     $t1, $zero, .Ls2_diag_clr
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
    jr      $ra
    addiu   $sp, $sp, 80

/* =========================================================================
 * Local bounded helpers (preserves $a0; uses $t0..$t9, $v0, $v1)
 * ========================================================================= */
.Lrsp_wait_halt:
    ori     $t8, $zero, 0xFFFF      /* bounded 65535 spins */
.Lrsp_wh_lp:
    lw      $t9, 0x10($s0)
    andi    $t9, $t9, 1
    bne     $t9, $zero, .Lrsp_wh_ok
    addiu   $t8, $t8, -1
    bne     $t8, $zero, .Lrsp_wh_lp
    nop
    ori     $t9, $zero, 2
    sw      $t9, 0x10($s0)          /* force halt on timeout */
.Lrsp_wh_ok:
    jr      $ra
    nop

.Lrsp_clean:
    ori     $t8, $zero, 0x2AAE
    sw      $t8, 0x10($s0)          /* SET_HALT | clear all */
    ori     $t8, $zero, 4096
.Lrsp_cl_dma:
    lw      $t9, 0x18($s0)
    beq     $t9, $zero, .Lrsp_cl_dma_ok
    addiu   $t8, $t8, -1
    bne     $t8, $zero, .Lrsp_cl_dma
    nop
.Lrsp_cl_dma_ok:
    sw      $zero, 0x1C($s0)        /* SP_SEMAPHORE = 0 */
    sw      $zero, 0x0600($s1)
    sw      $zero, 0x0604($s1)
    sw      $zero, 0x0608($s1)
    sw      $zero, 0x060C($s1)
    ori     $t8, $s1, 0x1000
    ori     $t9, $zero, 32
    ori     $t7, $zero, 0x000D
.Lrsp_cl_imem:
    sw      $t7, 0($t8)
    addiu   $t8, $t8, 4
    addiu   $t9, $t9, -1
    bne     $t9, $zero, .Lrsp_cl_imem
    nop
    jr      $ra
    nop

.Ltlb_unmap_all:
    mtc0    $zero, $5               /* PageMask = 0 */
    mtc0    $zero, $6               /* Wired = 0 */
    lui     $t8, 0x8000
    dmtc0   $t8, $10                /* EntryHi = unmatchable KSEG0 */
    dmtc0   $zero, $2               /* EntryLo0 = 0 */
    dmtc0   $zero, $3               /* EntryLo1 = 0 */
    or      $t8, $zero, $zero
    ori     $t9, $zero, 32
.Ltlb_unm_lp:
    mtc0    $t8, $0
    nop
    nop
    tlbwi
    nop
    nop
    addiu   $t8, $t8, 1
    bne     $t8, $t9, .Ltlb_unm_lp
    nop
    mtc0    $zero, $0
    nop
    nop
    jr      $ra
    nop

/* Test TLBWR with Wired = $a1 (>= 32) across 16 distinct VPNs:
 * returns 1 if ANY TLBWR was dropped (TLBP P-bit == 1), else 0. */
.Ltlbwr_oob_probe:
    mtc0    $zero, $5
    ori     $t8, $zero, 0x9017
    mtc0    $t8, $2
    mtc0    $zero, $3
    mtc0    $a1, $6                 /* Wired = 33 or 48 */
    nop
    nop
    nop
    or      $v0, $zero, $zero       /* any_miss = 0 */
    lui     $t6, 0x10A0             /* distinct VPN base */
    ori     $t7, $zero, 16          /* 16 trials */
.Ltlbwr_trial:
    dmtc0   $t6, $10                /* EntryHi = unique VPN (0x10A0_0000 + k*0x20000) */
    nop
    nop
    tlbwr
    nop
    nop
    tlbp
    nop
    nop
    mfc0    $t8, $0
    srl     $t8, $t8, 31            /* P-bit: 1 if TLBWR dropped (OOB Random >= 32) */
    or      $v0, $v0, $t8
    lui     $t9, 0x0002
    addu    $t6, $t6, $t9           /* next distinct VPN */
    addiu   $t7, $t7, -1
    bne     $t7, $zero, .Ltlbwr_trial
    nop
    mtc0    $zero, $6               /* restore Wired = 0 */
    nop
    nop
    jr      $ra
    nop

/* Execute single instruction $a1 at KUSEG 0x0005_0000 with Status=$a2 (EXL=1) via ERET.
 * Returns (exc_count << 16) | (vec << 8) | ((cause >> 2) & 0x1F) in $v0. */
.Lrun_priv_insn:
    lui     $t8, 0xA025
    sw      $a1, 0($t8)             /* target instruction */
    ori     $t9, $zero, 0x000C      /* syscall 0 */
    sw      $t9, 4($t8)
    sw      $zero, 8($t8)
    sw      $zero, 12($t8)
    lui     $t8, 0x0005
    cache   0x00, 0($t8)            /* Index_Invalidate_I */
    cache   0x00, 32($t8)
    nop
    nop
    nop
    diag_arm .Lrun_priv_rec, 1      /* flag 1: restore kernel status on exception */
    load64  $t8, 0x00000000, 0x00050000
    dmtc0   $t8, $14                /* EPC = 0x0005_0000 */
    mtc0    $a2, $12                /* target Status (EXL=1) */
    nop
    nop
    nop
    eret
    nop
.Lrun_priv_rec:
    diag_disarm
    pack_exc_code $v0
    jr      $ra
    nop

.Lpi_wait_idle:
    lui     $t8, 0x0002             /* bounded 131072 spins */
.Lpi_wi_lp:
    lw      $t9, 0x10($s0)
    andi    $t9, $t9, 3
    beq     $t9, $zero, .Lpi_wi_ok
    addiu   $t8, $t8, -1
    bne     $t8, $zero, .Lpi_wi_lp
    nop
.Lpi_wi_ok:
    jr      $ra
    nop

/* Issue PI_RD_LEN: $a1=PI_DRAM_ADDR, $a2=PI_CART_ADDR (0x13E0_xxxx), $a3=len; saves 2 words */
.Lpi_rd_probe:
    or      $s6, $ra, $zero
    bal     .Lpi_wait_idle
    nop
    ori     $t0, $zero, 2
    sw      $t0, 0x10($s0)
    sw      $a1, 0x00($s0)
    sw      $a2, 0x04($s0)
    sw      $a3, 0x08($s0)
    bal     .Lpi_wait_idle
    nop
    lw      $t1, 0x00($s0)          /* post PI_DRAM_ADDR */
    lw      $t2, 0x04($s0)          /* post PI_CART_ADDR */
    ori     $t0, $zero, 2
    sw      $t0, 0x10($s0)
    save32  $t1
    save32  $t2
    jr      $s6
    nop

/* Wait (bounded 4096 spins) for MI_INTR.DP (bit 5 = 0x20) */
.Ldp_wait_irq:
    lui     $t8, 0xA430
    ori     $t9, $zero, 4096
.Ldp_wi_lp:
    lw      $v0, 0x08($t8)
    andi    $v0, $v0, 0x20
    bne     $v0, $zero, .Ldp_wi_ok
    addiu   $t9, $t9, -1
    bne     $t9, $zero, .Ldp_wi_lp
    nop
.Ldp_wi_ok:
    jr      $ra
    nop

/* Drain a clean SYNC_FULL at 0x0024_1000..0x0024_1008 and clear DP IRQ */
.Ldp_drain_sync_full:
    or      $s6, $ra, $zero
    ori     $t0, $zero, 0x0015
    sw      $t0, 0x0C($s0)          /* clear XBUS/FREEZE/FLUSH */
    ori     $t0, $zero, 0x0800
    sw      $t0, 0x00($s1)          /* clear DP IRQ */
    load32  $t1, 0xA0241000
    lui     $t2, 0x2900             /* SYNC_FULL */
    sw      $t2, 0($t1)
    sw      $zero, 4($t1)
    load32  $t2, 0x00241000
    sw      $t2, 0x00($s0)          /* DPC_START */
    load32  $t2, 0x00241008
    sw      $t2, 0x04($s0)          /* DPC_END */
    bal     .Ldp_wait_irq
    nop
    ori     $t0, $zero, 0x0800
    sw      $t0, 0x00($s1)          /* clear DP IRQ */
    jr      $s6
    nop

/* Single 32-byte I-cache line MI_MODE helper: $a1=init, $a2=test -> $v0=pre, $v1=post */
    .balign 32
.Lmi_safe_step:
    ori     $t0, $zero, 0x1280
    sw      $t0, 0x00($s0)
    sw      $a1, 0x00($s0)
    lw      $v0, 0x00($s0)
    sw      $a2, 0x00($s0)
    lw      $v1, 0x00($s0)
    sw      $t0, 0x00($s0)
    lw      $zero, 0x00($s0)
    jr      $ra
    nop

/* =========================================================================
 * Local 3-vector exception trampoline & handler (uses ONLY $k0, $k1, ExcDiag)
 * ========================================================================= */
    .balign 4
.Ls2_trampoline:
    j       .Ls2_handler
    ori     $k0, $zero, 2           /* 0x8000_0000: TLB Refill */
    ori     $k0, $zero, 3           /* 0x8000_0080: XTLB Refill */
    ori     $k0, $zero, 1           /* 0x8000_0180: General Exception */

.Ls2_handler:
    lui     $k1, 0xA03F
    ori     $k1, $k1, 0xE800
    sw      $k0, 0x24($k1)          /* scratch_vec */
    lw      $k0, 0x00($k1)          /* exc_count */
    bne     $k0, $zero, .Ls2_inc
    nop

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

.Ls2_inc:
    lw      $k0, 0x00($k1)
    addiu   $k0, $k0, 1
    sw      $k0, 0x00($k1)

    /* Flag bit 0: restore saved_kernel_status with EXL=1, ERL=0 so ERET enters Kernel! */
    lw      $k0, 0x40($k1)
    andi    $k0, $k0, 1
    beq     $k0, $zero, .Ls2_chk_rec
    nop
    lw      $k0, 0x48($k1)
    ori     $k0, $k0, 6
    xori    $k0, $k0, 4             /* EXL=1, ERL=0, KSU=0 */
    mtc0    $k0, $12
    nop
    nop
    nop

.Ls2_chk_rec:
    lw      $k0, 0x08($k1)          /* recovery_pc (sign-extended KSEG0) */
    bne     $k0, $zero, .Ls2_eret
    nop
    dmfc0   $k0, $14
    daddiu  $k0, $k0, 4
.Ls2_eret:
    dmtc0   $k0, $14
    nop
    nop
    nop
    eret
    nop
probe_silicon2_end:
    nop
