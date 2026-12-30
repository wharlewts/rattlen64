/*
 * Handwritten MIPS III Wave-3 silicon tie-breaker probe kernel
 * (`next_tiebreak3`, Preflight 4699, Case IDs 4600-4603, 45 words total).
 *
 * Dissects the 4 brand-new "all-4-emulators-wrong" physical-N64 discoveries
 * from Wave 2 (`next_tiebreak2`):
 *   - 4699 ( 1): Preflight magic "TB03" (0x54423033)
 *   - 4600 (16): RSP SINGLE_STEP + BROKE + MTC0 c4 (SP_STATUS) dissection
 *   - 4601 ( 8): VR4300i LL -> MFC0 LLAddr CP0 hazard latency sweep & LL -> SC
 *   - 4602 (12): VR4300i OOB TLBR (Index = 32..63) CAM investigation
 *   - 4603 ( 8): AI_STATUS bit 19 (WC) & DACRATE/DMA state dissection
 *
 * Hardware-safe for physical N64 execution via SummerCart64 (`rom-write on`):
 *   - Bounded poll loops on all SP and AI waits (never infinite spin).
 *   - ZERO RDP commands (never wedges RCP across warm captures).
 *   - Zero duplicate TLB mappings; unmaps all 32 TLB slots with unique KSEG0 VPNs.
 *   - Zero live Joybus commands (`PIF[0x3F] == 0` untouched).
 *   - Restores AI_CONTROL=0 (with safe non-zero DACRATE), SP_STATUS, MI, PI, SI,
 *     Status, Config, FCSR, all 32 TLB slots, and all 3 exception vectors
 *     (0x8000_0000 / 0x0080 / 0x0180 + cache sync) before returning.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_tiebreak3
    .globl probe_tiebreak3_end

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

    /* Force LLBit = 0 via clean ERET */
    .macro clear_llbit lbl
    diag_arm \lbl, 0
    syscall 0
    nop
\lbl:
    diag_disarm
    .endm

    /* Pack (SP_STATUS << 16) | (SP_PC & 0xFFFF) into dst */
    .macro pack_sp_stat_pc dst
    lw      \dst, 0x10($s0)
    lw      $t8, 0x00($s2)
    sll     \dst, \dst, 16
    andi    $t8, $t8, 0xFFFF
    or      \dst, \dst, $t8
    .endm

/* =========================================================================
 * Entry: void probe_tiebreak3(uint32_t out[45]);
 * ========================================================================= */
probe_tiebreak3:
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
    la      $t3, .Ltb3_trampoline
    lw      $t8, 0($t3)             /* j .Ltb3_handler */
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
     * 4699 (1): Preflight magic "TB03" = 0x54423033
     * ===================================================================== */
    load32  $t0, 0x54423033
    save32  $t0

    /* =====================================================================
     * 4600 (16): RSP SINGLE_STEP + BROKE + MTC0 c4 (SP_STATUS) dissection
     * ===================================================================== */
    lui     $s0, 0xA404             /* SP_STATUS = 0x10($s0), SP_DMA_BUSY = 0x18($s0) */
    lui     $s1, 0xA400             /* DMEM = 0x0000($s1), IMEM = 0x1000($s1) */
    lui     $s2, 0xA408             /* SP_PC = 0x00($s2) */
    lui     $s3, 0xA430             /* MI_INTR = 0x08($s3) */

    /* --- Subtest A (4 words): Pure SINGLE_STEP (no MTC0 at all) --- */
    bal     .Lrsp_clean
    nop
    load32  $t0, 0x34010011         /* 0x00: ori $1, $0, 0x0011 */
    sw      $t0, 0x1000($s1)
    load32  $t0, 0x34020022         /* 0x04: ori $2, $0, 0x0022 */
    sw      $t0, 0x1004($s1)
    load32  $t0, 0x34030033         /* 0x08: ori $3, $0, 0x0033 */
    sw      $t0, 0x1008($s1)
    ori     $t0, $zero, 0x000D      /* 0x0C: break */
    sw      $t0, 0x100C($s1)
    sw      $zero, 0x00($s2)        /* SP_PC = 0 */

    /* 4600.0: SP_STATUS right after .Lrsp_clean */
    lw      $t1, 0x10($s0)
    save32  $t1

    /* 4600.1: SP_STATUS right after SET_SSTEP (0x0040) */
    ori     $t0, $zero, 0x0040
    sw      $t0, 0x10($s0)
    lw      $t1, 0x10($s0)
    save32  $t1

    /* 4600.2: (SP_STATUS<<16)|SP_PC after Step 0 (CLEAR_HALT only -> PC=4) */
    ori     $t0, $zero, 0x0001
    sw      $t0, 0x10($s0)
    bal     .Lrsp_wait_halt
    nop
    pack_sp_stat_pc $t1
    save32  $t1

    /* 4600.3: (SP_STATUS<<16)|SP_PC after Step 1 (CLEAR_HALT only -> PC=8) */
    ori     $t0, $zero, 0x0001
    sw      $t0, 0x10($s0)
    bal     .Lrsp_wait_halt
    nop
    pack_sp_stat_pc $t1
    save32  $t1

    /* --- Subtest B (4 words): Pure SINGLE_STEP with INT_ON_BREAK=1 --- */
    bal     .Lrsp_clean
    nop
    load32  $t0, 0x34010011         /* 0x00: ori $1, $0, 0x0011 */
    sw      $t0, 0x1000($s1)
    load32  $t0, 0x34020022         /* 0x04: ori $2, $0, 0x0022 */
    sw      $t0, 0x1004($s1)
    load32  $t0, 0x34030033         /* 0x08: ori $3, $0, 0x0033 */
    sw      $t0, 0x1008($s1)
    ori     $t0, $zero, 0x000D      /* 0x0C: break */
    sw      $t0, 0x100C($s1)
    sw      $zero, 0x00($s2)

    ori     $t0, $zero, 0x0148      /* SET_IOB | SET_SSTEP | CLEAR_INTR */
    sw      $t0, 0x10($s0)

    /* Step 0 */
    ori     $t0, $zero, 0x0001
    sw      $t0, 0x10($s0)
    bal     .Lrsp_wait_halt
    nop
    pack_sp_stat_pc $t1             /* 4600.4: (SP_STATUS<<16)|SP_PC */
    lw      $t2, 0x08($s3)
    andi    $t2, $t2, 1             /* 4600.5: MI_INTR_SP */
    save32  $t1
    save32  $t2

    /* Clear INTR only, then Step 1 */
    ori     $t0, $zero, 0x0008      /* CLEAR_INTR */
    sw      $t0, 0x10($s0)
    ori     $t0, $zero, 0x0001      /* CLEAR_HALT */
    sw      $t0, 0x10($s0)
    bal     .Lrsp_wait_halt
    nop
    pack_sp_stat_pc $t1             /* 4600.6: (SP_STATUS<<16)|SP_PC */
    lw      $t2, 0x08($s3)
    andi    $t2, $t2, 1             /* 4600.7: MI_INTR_SP */
    save32  $t1
    save32  $t2

    /* --- Subtest C (4 words): SSTEP=1 + MTC0 c4 CLEAR_SSTEP + Step 2 --- */
    bal     .Lrsp_clean
    nop
    load32  $t0, 0x34020020         /* 0x00: ori $2, $0, 0x0020 (CLEAR_SSTEP) */
    sw      $t0, 0x1000($s1)
    load32  $t0, 0x40822000         /* 0x04: mtc0 $2, c4 */
    sw      $t0, 0x1004($s1)
    load32  $t0, 0x34035555         /* 0x08: ori $3, $0, 0x5555 */
    sw      $t0, 0x1008($s1)
    load32  $t0, 0xAC030600         /* 0x0C: sw $3, 0x600($0) */
    sw      $t0, 0x100C($s1)
    ori     $t0, $zero, 0x000D      /* 0x10: break */
    sw      $t0, 0x1010($s1)
    sw      $zero, 0x00($s2)

    ori     $t0, $zero, 0x0040      /* SET_SSTEP */
    sw      $t0, 0x10($s0)

    /* Step 0 (ori $2, 0x20 -> PC=4) */
    ori     $t0, $zero, 0x0001
    sw      $t0, 0x10($s0)
    bal     .Lrsp_wait_halt
    nop
    pack_sp_stat_pc $t1             /* 4600.8 */
    save32  $t1

    /* Step 1 (mtc0 $2, c4 -> PC=8) */
    ori     $t0, $zero, 0x0001
    sw      $t0, 0x10($s0)
    bal     .Lrsp_wait_halt
    nop
    pack_sp_stat_pc $t1             /* 4600.9 */
    save32  $t1

    /* Step 2 (CLEAR_HALT -> does it stop at PC=0x0C or run to break at 0x14?) */
    ori     $t0, $zero, 0x0001
    sw      $t0, 0x10($s0)
    bal     .Lrsp_wait_halt
    nop
    pack_sp_stat_pc $t1             /* 4600.10 */
    lw      $t2, 0x0600($s1)        /* 4600.11: DMEM[0x600] */
    save32  $t1
    save32  $t2

    /* --- Subtest D (4 words): SSTEP=0 + MTC0 c4 SET_SSTEP & SET_HALT --- */
    /* Part D1: SSTEP=0, MTC0 c4 SET_SSTEP */
    bal     .Lrsp_clean
    nop
    load32  $t0, 0x34020040         /* 0x00: ori $2, $0, 0x0040 (SET_SSTEP) */
    sw      $t0, 0x1000($s1)
    load32  $t0, 0x40822000         /* 0x04: mtc0 $2, c4 */
    sw      $t0, 0x1004($s1)
    sw      $zero, 0x1008($s1)      /* 0x08: nop */
    load32  $t0, 0x34032222         /* 0x0C: ori $3, $0, 0x2222 */
    sw      $t0, 0x100C($s1)
    load32  $t0, 0xAC030604         /* 0x10: sw $3, 0x604($0) */
    sw      $t0, 0x1010($s1)
    ori     $t0, $zero, 0x000D      /* 0x14: break */
    sw      $t0, 0x1014($s1)
    sw      $zero, 0x00($s2)

    ori     $t0, $zero, 0x0005      /* CLEAR_HALT | CLEAR_BROKE (SSTEP=0) */
    sw      $t0, 0x10($s0)
    bal     .Lrsp_wait_halt
    nop
    pack_sp_stat_pc $t1             /* 4600.12 */
    lw      $t2, 0x0604($s1)        /* 4600.13: DMEM[0x604] */
    save32  $t1
    save32  $t2

    /* Part D2: SSTEP=0, RSP self-halt via MTC0 c4 SET_HALT (0x0002) */
    bal     .Lrsp_clean
    nop
    load32  $t0, 0x34020002         /* 0x00: ori $2, $0, 0x0002 (SET_HALT) */
    sw      $t0, 0x1000($s1)
    load32  $t0, 0x40822000         /* 0x04: mtc0 $2, c4 */
    sw      $t0, 0x1004($s1)
    load32  $t0, 0x34037777         /* 0x08: ori $3, $0, 0x7777 */
    sw      $t0, 0x1008($s1)
    load32  $t0, 0xAC030608         /* 0x0C: sw $3, 0x608($0) */
    sw      $t0, 0x100C($s1)
    ori     $t0, $zero, 0x000D      /* 0x10: break */
    sw      $t0, 0x1010($s1)
    sw      $zero, 0x00($s2)

    ori     $t0, $zero, 0x0005      /* CLEAR_HALT | CLEAR_BROKE (SSTEP=0) */
    sw      $t0, 0x10($s0)
    bal     .Lrsp_wait_halt
    nop
    pack_sp_stat_pc $t1             /* 4600.14 */
    lw      $t2, 0x0608($s1)        /* 4600.15: DMEM[0x608] */
    save32  $t1
    save32  $t2

    bal     .Lrsp_clean
    nop

    /* =====================================================================
     * 4601 (8): VR4300i LL -> MFC0 LLAddr CP0 hazard latency sweep & LL->SC
     * ===================================================================== */
    lui     $s0, 0xA024             /* uncached KSEG1 scratch 0xA024_0000 */
    load32  $t0, 0x11110000
    sw      $t0, 0x0000($s0)
    addiu   $t0, $t0, 1
    sw      $t0, 0x0010($s0)
    addiu   $t0, $t0, 1
    sw      $t0, 0x0020($s0)
    addiu   $t0, $t0, 1
    sw      $t0, 0x0030($s0)
    addiu   $t0, $t0, 1
    sw      $t0, 0x0040($s0)
    addiu   $t0, $t0, 1
    sw      $t0, 0x0050($s0)
    addiu   $t0, $t0, 1
    sw      $t0, 0x0060($s0)
    addiu   $t0, $t0, 1
    sw      $t0, 0x0070($s0)
    addiu   $t0, $t0, 1
    sw      $t0, 0x00F0($s0)

    /* Prime LLAddr with a known distinct value (0xA024_00F0 -> 0x0002_400F) */
    ll      $t9, 0x00F0($s0)
    nop
    nop
    nop
    nop
    nop

    /* 4601.0: LL +0x00 -> 0 nops -> MFC0 LLAddr (stale=0x2400F vs fresh=0x24000) */
    ll      $t9, 0x0000($s0)
    mfc0    $t1, $17
    nop
    nop
    save32  $t1
    nop
    nop

    /* 4601.1: LL +0x10 -> 1 nop -> MFC0 LLAddr (stale=0x24000 vs fresh=0x24001) */
    ll      $t9, 0x0010($s0)
    nop
    mfc0    $t1, $17
    nop
    nop
    save32  $t1
    nop
    nop

    /* 4601.2: LL +0x20 -> 2 nops -> MFC0 LLAddr (stale=0x24001 vs fresh=0x24002) */
    ll      $t9, 0x0020($s0)
    nop
    nop
    mfc0    $t1, $17
    nop
    nop
    save32  $t1
    nop
    nop

    /* 4601.3: LL +0x30 -> 3 nops -> MFC0 LLAddr (stale=0x24002 vs fresh=0x24003) */
    ll      $t9, 0x0030($s0)
    nop
    nop
    nop
    mfc0    $t1, $17
    nop
    nop
    save32  $t1
    nop
    nop

    /* 4601.4: LL +0x40 -> 4 nops -> MFC0 LLAddr (stale=0x24003 vs fresh=0x24004) */
    ll      $t9, 0x0040($s0)
    nop
    nop
    nop
    nop
    mfc0    $t1, $17
    nop
    nop
    save32  $t1
    nop
    nop

    /* 4601.5: LLBit=0 -> LL +0x50 -> 0 nops -> SC (rt result: 1 vs 0) */
    clear_llbit .L4601_clr0
    load32  $t1, 0xAAAA0001
    ll      $t9, 0x0050($s0)
    sc      $t1, 0x0050($s0)
    nop
    save32  $t1

    /* 4601.6: LLBit=0 -> LL +0x60 -> 1 nop -> SC (rt result: 1 vs 0) */
    clear_llbit .L4601_clr1
    load32  $t1, 0xAAAA0002
    ll      $t9, 0x0060($s0)
    nop
    sc      $t1, 0x0060($s0)
    nop
    save32  $t1

    /* 4601.7: LLBit=0 -> LL +0x70 -> 2 nops -> SC (rt result: 1 vs 0) */
    clear_llbit .L4601_clr2
    load32  $t1, 0xAAAA0003
    ll      $t9, 0x0070($s0)
    nop
    nop
    sc      $t1, 0x0070($s0)
    nop
    save32  $t1

    /* =====================================================================
     * 4602 (12): VR4300i OOB TLBR (Index = 32..63) CAM investigation
     * ===================================================================== */
    /* Test A (6 words): all 32 slots set to unique KSEG0 sentinels
     * EntryHi = 0x8000_0000 + slot*0x2000, PageMask=0, EntryLo0/1=0 */
    bal     .Ltlb_unmap_all
    nop

    /* 4602.0: Index=32 -> EntryHi */
    ori     $a1, $zero, 32
    bal     .Ltlbr_oob
    nop
    save32  $v0

    /* 4602.1: Index=33 -> EntryHi */
    ori     $a1, $zero, 33
    bal     .Ltlbr_oob
    nop
    save32  $v0

    /* 4602.2 & 4602.3: Index=37 -> EntryHi & PageMask */
    ori     $a1, $zero, 37
    bal     .Ltlbr_oob
    nop
    save32  $v0
    save32  $v1

    /* 4602.4: Index=47 -> EntryHi */
    ori     $a1, $zero, 47
    bal     .Ltlbr_oob
    nop
    save32  $v0

    /* 4602.5: Index=63 -> EntryHi */
    ori     $a1, $zero, 63
    bal     .Ltlbr_oob
    nop
    save32  $v0

    /* Test B (6 words): populate slot 5 with Wave-2 sentinel
     * EntryHi=0x1050_0055, PageMask=0x6000, EntryLo0=0x9156, EntryLo1=0 */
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

    /* 4602.6..9: Index=37 -> EntryHi, PageMask, EntryLo0, EntryLo1 */
    ori     $a1, $zero, 37
    bal     .Ltlbr_oob
    nop
    save32  $v0
    save32  $v1
    save32  $t4
    save32  $t5

    /* 4602.10: Index=32 -> EntryHi (while slot 5 = 0x1050_0055) */
    ori     $a1, $zero, 32
    bal     .Ltlbr_oob
    nop
    save32  $v0

    /* Mutate slot 5 -> EntryHi=0x2AA0_00AA, PageMask=0x1E000, EntryLo0=0, EntryLo1=0x9556 */
    ori     $t8, $zero, 5
    mtc0    $t8, $0
    load32  $t8, 0x0001E000
    mtc0    $t8, $5
    load64  $t8, 0x00000000, 0x2AA000AA
    dmtc0   $t8, $10
    mtc0    $zero, $2
    ori     $t8, $zero, 0x9556
    mtc0    $t8, $3
    nop
    nop
    nop
    tlbwi
    nop
    nop
    nop

    /* 4602.11: Index=37 -> EntryHi after slot 5 changed (wired-OR vs constant open-bus) */
    ori     $a1, $zero, 37
    bal     .Ltlbr_oob
    nop
    save32  $v0

    bal     .Ltlb_unmap_all
    nop

    /* =====================================================================
     * 4603 (8): AI_STATUS bit 19 (WC) & DACRATE/DMA state dissection
     * ===================================================================== */
    /* Zero 128-byte silent audio buffer at 0xA024_2000..0xA024_207F */
    load32  $t0, 0xA0242000
    ori     $t1, $zero, 32
.L4603_clr_buf:
    sw      $zero, 0($t0)
    addiu   $t0, $t0, 4
    addiu   $t1, $t1, -1
    bne     $t1, $zero, .L4603_clr_buf
    nop

    lui     $s0, 0xA450             /* AI base */

    /* (a) 4603.0: AI_CONTROL=0, DACRATE=0 -> raw AI_STATUS */
    sw      $zero, 0x08($s0)        /* AI_CONTROL = 0 */
    sw      $zero, 0x10($s0)        /* AI_DACRATE = 0 */
    sw      $zero, 0x0C($s0)        /* ack AI_STATUS */
    lw      $t1, 0x0C($s0)
    save32  $t1

    /* (b) 4603.1: AI_CONTROL=1, DACRATE=0 -> raw AI_STATUS */
    ori     $t0, $zero, 1
    sw      $t0, 0x08($s0)          /* AI_CONTROL = 1 */
    lw      $t1, 0x0C($s0)
    save32  $t1

    /* (c) 4603.2: AI_CONTROL=1, DACRATE=1519, BITRATE=15 (before DMA) -> raw AI_STATUS */
    ori     $t0, $zero, 1519
    sw      $t0, 0x10($s0)          /* AI_DACRATE = 1519 */
    ori     $t0, $zero, 15
    sw      $t0, 0x14($s0)          /* AI_BITRATE = 15 */
    ori     $t0, $zero, 1
    sw      $t0, 0x08($s0)          /* AI_CONTROL = 1 */
    lw      $t1, 0x0C($s0)
    save32  $t1

    /* (d) 4603.3: immediately after queuing 1st silent 64B buffer (AI_LEN=64) */
    load32  $t0, 0x00242000
    sw      $t0, 0x00($s0)          /* AI_DRAM_ADDR */
    ori     $t0, $zero, 64
    sw      $t0, 0x04($s0)          /* AI_LEN = 64 */
    lw      $t1, 0x0C($s0)
    save32  $t1

    /* (e) 4603.4: immediately after queuing 2nd silent 64B buffer (FIFO full) */
    load32  $t0, 0x00242040
    sw      $t0, 0x00($s0)          /* AI_DRAM_ADDR */
    ori     $t0, $zero, 64
    sw      $t0, 0x04($s0)          /* AI_LEN = 64 */
    lw      $t1, 0x0C($s0)
    save32  $t1

    /* Capture (h) DURING active playback: 4 rapid back-to-back lw AI_STATUS OR-diff */
    lw      $t2, 0x0C($s0)
    lw      $t3, 0x0C($s0)
    lw      $t4, 0x0C($s0)
    lw      $t5, 0x0C($s0)
    xor     $t6, $t2, $t3
    xor     $t7, $t3, $t4
    xor     $t8, $t4, $t5
    or      $s4, $t6, $t7
    or      $s4, $s4, $t8           /* $s4 = (s0^s1) | (s1^s2) | (s2^s3) */

    /* (f) 4603.5: bounded poll drain (wait AI_BUSY bit 30 == 0), mask [31,30,25,24,20,19,0] */
    lui     $t8, 0x0002             /* 131072 bounded spins */
    lui     $t7, 0x4000             /* AI_BUSY mask */
.L4603_drain:
    lw      $t1, 0x0C($s0)
    and     $t9, $t1, $t7
    beq     $t9, $zero, .L4603_drained
    addiu   $t8, $t8, -1
    bne     $t8, $zero, .L4603_drain
    nop
.L4603_drained:
    lw      $t1, 0x0C($s0)
    load32  $t2, 0xC3180001
    and     $t1, $t1, $t2
    save32  $t1

    /* (g) 4603.6: AI_CONTROL=0 after drain -> raw AI_STATUS */
    sw      $zero, 0x08($s0)        /* AI_CONTROL = 0 */
    sw      $zero, 0x0C($s0)        /* ack AI_STATUS */
    lw      $t1, 0x0C($s0)
    save32  $t1

    /* (h) 4603.7: 4x rapid back-to-back AI_STATUS OR-diff captured during active playback */
    save32  $s4

    /* Clean AI state (AI_CONTROL=0, AI_STATUS=0 ack, DACRATE=1519 safe) */
    sw      $zero, 0x08($s0)
    sw      $zero, 0x0C($s0)

    /* =====================================================================
     * Full Clean Teardown (mandatory before n64p_finish() on real N64!)
     * ===================================================================== */
    ctc1    $zero, $31
    mtc0    $zero, $5               /* PageMask = 0 */
    mtc0    $zero, $6               /* Wired = 0 */
    mtc0    $zero, $0               /* Index = 0 */
    mtc0    $zero, $10              /* EntryHi = 0 */

    lui     $t0, 0xA430
    ori     $t1, $zero, 0x1280
    sw      $t1, 0x00($t0)          /* MI_MODE clear repeat/ebus/upper */
    ori     $t1, $zero, 0x0555
    sw      $t1, 0x0C($t0)          /* MI_INTR_MASK clear all */
    lui     $t0, 0xA450
    sw      $zero, 0x08($t0)        /* AI_CONTROL = 0 */
    sw      $zero, 0x0C($t0)        /* ack AI_STATUS */
    lui     $t0, 0xA404
    load32  $t1, 0x00AAAAAE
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
.Ltb3_diag_clr:
    sw      $zero, 0($t0)
    addiu   $t0, $t0, 4
    addiu   $t1, $t1, -1
    bne     $t1, $zero, .Ltb3_diag_clr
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
    load32  $t8, 0x00AAAAAE
    sw      $t8, 0x10($s0)          /* SET_HALT | CLEAR_BROKE | CLEAR_INTR | CLEAR_SSTEP | CLEAR_IOB | CLEAR_SIG0..7 */
    ori     $t8, $zero, 4096
.Lrsp_cl_dma:
    lw      $t9, 0x18($s0)
    beq     $t9, $zero, .Lrsp_cl_dma_ok
    addiu   $t8, $t8, -1
    bne     $t8, $zero, .Lrsp_cl_dma
    nop
.Lrsp_cl_dma_ok:
    sw      $zero, 0x1C($s0)        /* SP_SEMAPHORE = 0 */
    /* Zero DMEM 0x600..0x60C */
    sw      $zero, 0x0600($s1)
    sw      $zero, 0x0604($s1)
    sw      $zero, 0x0608($s1)
    sw      $zero, 0x060C($s1)
    /* Fill IMEM 0x00..0x7C with BREAK (0x0000000D) */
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

/* Unmap all 32 TLB slots with unique KSEG0 sentinels: EntryHi = 0x8000_0000 + slot*0x2000 */
.Ltlb_unmap_all:
    mtc0    $zero, $5               /* PageMask = 0 */
    mtc0    $zero, $6               /* Wired = 0 */
    dmtc0   $zero, $2               /* EntryLo0 = 0 */
    dmtc0   $zero, $3               /* EntryLo1 = 0 */
    lui     $t6, 0x8000             /* EntryHi = 0xFFFF_FFFF_8000_0000 */
    or      $t8, $zero, $zero
    ori     $t9, $zero, 32
.Ltlb_unm_lp:
    mtc0    $t8, $0
    dmtc0   $t6, $10
    nop
    nop
    tlbwi
    nop
    nop
    addiu   $t6, $t6, 0x2000        /* next unique KSEG0 VPN2 (sign-extended) */
    addiu   $t8, $t8, 1
    bne     $t8, $t9, .Ltlb_unm_lp
    nop
    mtc0    $zero, $0
    nop
    nop
    jr      $ra
    nop

/* Run TLBR at Index = $a1 after zeroing PageMask/EntryHi/EntryLo0/EntryLo1.
 * Returns: $v0 = EntryHi, $v1 = PageMask, $t4 = EntryLo0, $t5 = EntryLo1. */
.Ltlbr_oob:
    mtc0    $zero, $5
    dmtc0   $zero, $10
    dmtc0   $zero, $2
    dmtc0   $zero, $3
    mtc0    $a1, $0
    nop
    nop
    nop
    tlbr
    nop
    nop
    nop
    mfc0    $v0, $10
    mfc0    $v1, $5
    mfc0    $t4, $2
    mfc0    $t5, $3
    nop
    nop
    jr      $ra
    nop

/* =========================================================================
 * Local 3-vector exception trampoline & handler (uses ONLY $k0, $k1, ExcDiag)
 * ========================================================================= */
    .balign 4
.Ltb3_trampoline:
    j       .Ltb3_handler
    ori     $k0, $zero, 2           /* 0x8000_0000: TLB Refill */
    ori     $k0, $zero, 3           /* 0x8000_0080: XTLB Refill */
    ori     $k0, $zero, 1           /* 0x8000_0180: General Exception */

.Ltb3_handler:
    lui     $k1, 0xA03F
    ori     $k1, $k1, 0xE800
    sw      $k0, 0x24($k1)          /* scratch_vec */
    lw      $k0, 0x00($k1)          /* exc_count */
    bne     $k0, $zero, .Ltb3_inc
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

.Ltb3_inc:
    lw      $k0, 0x00($k1)
    addiu   $k0, $k0, 1
    sw      $k0, 0x00($k1)

    lw      $k0, 0x40($k1)
    andi    $k0, $k0, 1
    beq     $k0, $zero, .Ltb3_chk_rec
    nop
    lw      $k0, 0x48($k1)
    ori     $k0, $k0, 6
    xori    $k0, $k0, 4             /* EXL=1, ERL=0, KSU=0 */
    mtc0    $k0, $12
    nop
    nop
    nop

.Ltb3_chk_rec:
    lw      $k0, 0x08($k1)          /* recovery_pc (sign-extended KSEG0) */
    bne     $k0, $zero, .Ltb3_eret
    nop
    dmfc0   $k0, $14
    daddiu  $k0, $k0, 4
.Ltb3_eret:
    dmtc0   $k0, $14
    nop
    nop
    nop
    eret
    nop
probe_tiebreak3_end:
