/*
 * Handwritten MIPS III physical-N64-confirmed regression kernel
 * (`next_silicon`, Preflight 4499, Case IDs 4400-4401, 4403-4413, 101 words).
 *
 * Covers the 101 deterministic architectural checks verified 6/6 on physical
 * N64 silicon across paired normal and silent warm captures (excluding the
 * open non-canonical 32-bit DIV quirk, live warm-reset DP counters c14/c15,
 * and the BE=0 endian-switch probe artifact).
 *
 * Safety invariants:
 *   - Bounded retry limits on every SP / SI / PI hardware poll (zero infinite loops).
 *   - Zero timing assumptions (pure architectural state, regs, bytes, exceptions).
 *   - PI_RD_LEN targets ONLY safe cart SDRAM scratch 0x13E0_0000.
 *   - SI DMA keeps PIF RAM byte 63 == 0x00 (zero Joybus commands) and restores
 *     PIF RAM to all zeroes before returning.
 *   - Restores Status, Config, FCSR=0, PageMask=0, Wired=0, EntryHi=0, all 32
 *     TLB entries unmapped, RSP halted, PI/SI/MI interrupts cleared, and all 3
 *     exception vectors (0x8000_0000 / 0x0080 / 0x0180) + cache sync on exit.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_silicon
    .globl probe_silicon_end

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
    .macro diag_arm rec_lbl
    sw      $zero, 0x00($s7)        /* exc_count = 0 */
    ori     $t8, $zero, 4
    sw      $t8, 0x04($s7)          /* max_exc = 4 */
    la      $t8, \rec_lbl
    sw      $t8, 0x08($s7)          /* recovery_pc */
    sw      $zero, 0x0C($s7)        /* first_vec */
    sw      $zero, 0x10($s7)        /* first_cause */
    sw      $zero, 0x14($s7)        /* first_epc */
    sw      $zero, 0x18($s7)        /* first_badvaddr */
    sw      $zero, 0x1C($s7)        /* first_fcsr */
    sw      $zero, 0x20($s7)        /* first_status */
    .endm

    .macro diag_disarm
    sw      $zero, 0x08($s7)
    .endm

    /* Force LLBit = 0 via clean ERET (guaranteed by VR4300i spec) */
    .macro clear_llbit lbl
    diag_arm \lbl
    syscall 0
\lbl:
    diag_disarm
    .endm

    /* Pack (exc_count << 16) | (vec << 8) | (cause & 0x7C) into dst */
    .macro pack_exc_basic dst
    lw      \dst, 0x00($s7)
    lw      $t8, 0x0C($s7)
    lw      $t9, 0x10($s7)
    sll     \dst, \dst, 16
    sll     $t8, $t8, 8
    andi    $t9, $t9, 0x007C
    or      \dst, \dst, $t8
    or      \dst, \dst, $t9
    .endm

    .macro tlb_write slot, pm, ehi, lo0, lo1
    ori     $t8, $zero, \slot
    mtc0    $t8, $0                 /* Index */
    load32  $t8, \pm
    mtc0    $t8, $5                 /* PageMask */
    load32  $t8, \ehi
    mtc0    $t8, $10                /* EntryHi */
    load32  $t8, \lo0
    mtc0    $t8, $2                 /* EntryLo0 */
    load32  $t8, \lo1
    mtc0    $t8, $3                 /* EntryLo1 */
    nop
    nop
    nop
    tlbwi
    nop
    nop
    nop
    .endm

    /* 4401 helper: outer taken BEQ + inner branch in DS + faulting insn at L_target */
    .macro test_bds_exc inner_op, lbl, fault_insn:vararg
    diag_arm \lbl\()_rec
\lbl\()_base:
    beq     $zero, $zero, \lbl\()_tgt
    \inner_op $zero, $zero, \lbl\()_oth
    syscall 0
    j       \lbl\()_rec
    nop
\lbl\()_tgt:
    \fault_insn
    j       \lbl\()_rec
    nop
\lbl\()_oth:
    ori     $s0, $s0, 0x100
\lbl\()_rec:
    diag_disarm
    lw      $t0, 0x00($s7)          /* exc_count */
    lw      $t1, 0x0C($s7)          /* vec */
    lw      $t2, 0x10($s7)          /* cause */
    sll     $t0, $t0, 24
    srl     $t3, $t2, 31            /* BD bit */
    sll     $t3, $t3, 20
    sll     $t1, $t1, 16
    andi    $t2, $t2, 0x007C
    or      $t0, $t0, $t3
    or      $t0, $t0, $t1
    or      $t0, $t0, $t2
    save32  $t0
    lw      $t4, 0x14($s7)          /* first_epc */
    la      $t5, \lbl\()_base
    subu    $t4, $t4, $t5           /* epc_offset: 0x04 on N64 silicon */
    save32  $t4
    .endm

    /* 4408 helper: BC1F/T/FL/TL FCSR.Cause preservation test */
    .macro test_bc1_cause c_bit, rt_code, lbl
    ctc1    $zero, $31
    nop
    nop
    lui     $t8, (0x0101 | (\c_bit << 7))
    ori     $t8, $t8, 0xF07C        /* FS=1, C=c_bit, Cause=VZOUI, En=0, Flags=VZOUI */
    ctc1    $t8, $31
    nop
    nop
    .word   (0x45000002 | (\rt_code << 16))
    nop                             /* delay slot */
    j       \lbl\()_done
    nop
\lbl\()_done:
    cfc1    $t0, $31
    nop
    save32  $t0
    .endm

    /* 4409 helper: dual-cause O|I trap FCSR inside handler */
    .macro test_oi_trap fcsr_val, lbl, insn:vararg
    ctc1    $zero, $31
    nop
    nop
    load32  $t8, \fcsr_val
    ctc1    $t8, $31
    nop
    nop
    diag_arm \lbl
    \insn
    nop
\lbl:
    diag_disarm
    lw      $t0, 0x1C($s7)          /* first_fcsr captured inside trap handler */
    save32  $t0
    .endm

    /* 4410 helper: small-exp cancellation x - x with FS=1 */
    .macro test_cancel_s fcsr_val, lbl
    ctc1    $zero, $31
    nop
    nop
    load32  $t8, 0xDEADBEEF
    mtc1    $t8, $f6                /* sentinel destination */
    load32  $t8, \fcsr_val
    ctc1    $t8, $31
    nop
    nop
    diag_arm \lbl
    sub.s   $f6, $f2, $f2
    nop
\lbl:
    diag_disarm
    mfc1    $t0, $f6                /* result word */
    save32  $t0
    lw      $t1, 0x00($s7)          /* exc_count */
    bne     $t1, $zero, \lbl\()_trp
    nop
    cfc1    $t2, $31                /* live FCSR (not trapped) */
    j       \lbl\()_sv
    nop
\lbl\()_trp:
    lw      $t2, 0x1C($s7)          /* handler FCSR (trapped) */
\lbl\()_sv:
    sll     $t1, $t1, 28
    or      $t2, $t2, $t1           /* (trapped << 28) | fcsr */
    save32  $t2
    .endm

    /* 4413 Part A helper: BLTZAL/BGEZALL/BLTZALL/BGEZAL $ra with old $ra = +1.
     * Emitted as raw REGIMM word because GAS rejects rs==$31 on *AL branches.
     * Target offset = +3 words (past DS + J + NOP to target ori $t0, $t0, 2). */
    .macro test_ra_branch rt_code, lbl
    or      $t0, $zero, $zero
    ori     $ra, $zero, 1           /* old $ra = +1 (>= 0, NOT < 0) */
\lbl\()_br:
    .word   (0x07E00003 | (\rt_code << 16))
    ori     $t0, $t0, 1             /* +0x04: delay slot ran */
    j       \lbl\()_end             /* +0x08 */
    nop                             /* +0x0C */
\lbl\()_tgt:
    ori     $t0, $t0, 2             /* +0x10: branch taken */
\lbl\()_end:
    la      $t1, \lbl\()_br
    subu    $t2, $ra, $t1           /* new_ra - br_pc (expect 8) */
    sll     $t0, $t0, 16
    andi    $t2, $t2, 0xFFFF
    or      $t0, $t0, $t2
    save32  $t0
    .endm

/* =========================================================================
 * Entry: void probe_silicon(uint32_t out[101]);
 * ========================================================================= */
probe_silicon:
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

    /* Save original Status ($12) and Config ($16) */
    mfc0    $t0, $12
    mfc0    $t1, $16
    nop
    sw      $t0, 36($sp)
    sw      $t1, 40($sp)

    /* Save original 3 exception vector pairs (0x0000, 0x0080, 0x0180) */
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

    /* Patch 0x8000_0000 (vec=2 TLB Refill), 0x8000_0080 (vec=3 XTLB), 0x8000_0180 (vec=1 General) */
    la      $t3, .Lsil_trampoline
    lw      $t8, 0($t3)             /* j .Lsil_handler */
    lw      $t9, 4($t3)             /* ori $k0, $zero, 2 */
    sw      $t8, 0x0000($t2)
    sw      $t9, 0x0004($t2)
    lw      $t9, 8($t3)             /* ori $k0, $zero, 3 */
    sw      $t8, 0x0080($t2)
    sw      $t9, 0x0084($t2)
    lw      $t9, 12($t3)            /* ori $k0, $zero, 1 */
    sw      $t8, 0x0180($t2)
    sw      $t9, 0x0184($t2)
    publish_vec $t2, 0x0000
    publish_vec $t2, 0x0080
    publish_vec $t2, 0x0180

    /* Ensure clean Status = 0x3400_0000 (CU0=1, CU1=1, FR=1, KX=0) & FCSR = 0 */
    lui     $t0, 0x3400
    mtc0    $t0, $12
    ctc1    $zero, $31
    nop
    nop
    nop

    lui     $s7, 0xA03F
    ori     $s7, $s7, 0xE800        /* uncached ExcDiag */

    /* =====================================================================
     * 4499 (1): Preflight magic "SI01" = 0x53493031
     * ===================================================================== */
    load32  $t0, 0x53493031
    save32  $t0

    /* =====================================================================
     * 4400 (10): SC/SCD with LLBit==0 + LL+SC positive control
     * ===================================================================== */
    /* Sub1: SC LLBit=0 on misaligned 0xA024_5002 */
    load32  $s0, 0xA0245000
    load32  $t0, 0x11223344
    sw      $t0, 0($s0)
    clear_llbit .L4400_clr1
    load32  $t1, 0x55667788
    diag_arm .L4400_rec1
    sc      $t1, 2($s0)
.L4400_rec1:
    diag_disarm
    pack_exc_basic $t2
    lw      $t3, 0($s0)
    load32  $t4, 0x11223344
    xor     $t3, $t3, $t4
    sltiu   $t3, $t3, 1             /* mem_unchanged (1) */
    sll     $t3, $t3, 24
    or      $t2, $t2, $t3
    save32  $t2
    save32  $t1

    /* Sub2: SCD LLBit=0 on misaligned 0xA024_5004 */
    load32  $t0, 0x11223344
    sw      $t0, 0($s0)
    load32  $t0, 0x55667788
    sw      $t0, 4($s0)
    clear_llbit .L4400_clr2
    load32  $t1, 0xAABBCCDD
    diag_arm .L4400_rec2
    scd     $t1, 4($s0)
.L4400_rec2:
    diag_disarm
    pack_exc_basic $t2
    lw      $t3, 0($s0)
    load32  $t4, 0x11223344
    xor     $t3, $t3, $t4
    lw      $t5, 4($s0)
    load32  $t6, 0x55667788
    xor     $t5, $t5, $t6
    or      $t3, $t3, $t5
    sltiu   $t3, $t3, 1             /* mem_unchanged (1) */
    sll     $t3, $t3, 24
    or      $t2, $t2, $t3
    save32  $t2
    save32  $t1

    /* Sub3: SC LLBit=0 on unmapped KUSEG 0x0040_0000 */
    clear_llbit .L4400_clr3
    load32  $s1, 0x00400000
    load32  $t1, 0xCAFEBABE
    diag_arm .L4400_rec3
    sc      $t1, 0($s1)
.L4400_rec3:
    diag_disarm
    pack_exc_basic $t2
    save32  $t2
    save32  $t1

    /* Sub4: SC LLBit=0 on mapped D=0 TLB page 0x1002_0000 -> PA 0x0024_2000 */
    tlb_write 0, 0x00000000, 0x10020000, 0x00009093, 0x000090D3
    clear_llbit .L4400_clr4
    load32  $s1, 0x10020000
    load32  $t1, 0x13572468
    diag_arm .L4400_rec4
    sc      $t1, 0($s1)
.L4400_rec4:
    diag_disarm
    pack_exc_basic $t2
    save32  $t2
    save32  $t1
    /* Immediately unmap slot 0 */
    tlb_write 0, 0x00000000, 0x80000000, 0x00000000, 0x00000000

    /* Sub5: Positive control LL then SC (LLBit==1) on misaligned 0x8024_5002 */
    load32  $s0, 0x80245000
    load32  $t0, 0x11223344
    sw      $t0, 0($s0)
    load32  $t1, 0x99887766
    diag_arm .L4400_rec5
    ll      $t3, 0($s0)             /* sets LLBit = 1 */
    sc      $t1, 2($s0)             /* misaligned AdES -> preserves $t1 */
.L4400_rec5:
    diag_disarm
    pack_exc_basic $t2
    save32  $t2
    save32  $t1

    /* =====================================================================
     * 4401 (8): CPU branch-in-delay-slot exception EPC
     * ===================================================================== */
    load32  $s1, 0x7FFFFFFF
    ori     $s2, $zero, 1
    load32  $s3, 0xA0245002
    test_bds_exc bne, .L4401_1, syscall 0
    test_bds_exc beq, .L4401_2, syscall 0
    test_bds_exc bne, .L4401_3, add $t7, $s1, $s2
    test_bds_exc beq, .L4401_4, lw $t7, 0($s3)

    /* =====================================================================
     * 4403 (8), 4404 (4), 4405 (6): RSP BDS, MTC0 RO regs, Undef SPECIAL
     * ===================================================================== */
    lui     $s0, 0xA404             /* SP registers */
    lui     $s1, 0xA400             /* DMEM / IMEM */
    lui     $s2, 0xA408             /* SP_PC */

    /* Halt RSP cleanly and wait for SP DMA idle (bounded) */
    ori     $t0, $zero, 0x2AAE
    sw      $t0, 0x10($s0)          /* SP_STATUS = SET_HALT | clear flags */
    ori     $t1, $zero, 0xFFFF
.Lrsp_dma_w:
    lw      $t2, 0x18($s0)          /* SP_DMA_BUSY */
    beq     $t2, $zero, .Lrsp_dma_ok
    addiu   $t1, $t1, -1
    bne     $t1, $zero, .Lrsp_dma_w
    nop
.Lrsp_dma_ok:
    /* Clear DMEM output area 0x400..0x47F (32 words) */
    ori     $t0, $s1, 0x0400
    ori     $t1, $zero, 32
.Lrsp_clr_dmem:
    sw      $zero, 0($t0)
    addiu   $t0, $t0, 4
    addiu   $t1, $t1, -1
    bne     $t1, $zero, .Lrsp_clr_dmem
    nop

    /* Upload 168 words of RSP microcode to IMEM 0xA400_1000 */
    la      $t0, .Lrsp_imem_words
    ori     $t1, $s1, 0x1000
    ori     $t2, $zero, 168
.Lrsp_copy_imem:
    lw      $t3, 0($t0)
    sw      $t3, 0($t1)
    addiu   $t0, $t0, 4
    addiu   $t1, $t1, 4
    addiu   $t2, $t2, -1
    bne     $t2, $zero, .Lrsp_copy_imem
    nop

    /* Zero DP counters & DPC_CURRENT cleanly before 4404 (safe on warm reset) */
    lui     $t0, 0xA410
    sw      $zero, 0x00($t0)        /* DPC_START = 0 */
    sw      $zero, 0x04($t0)        /* DPC_END = 0 */
    ori     $t1, $zero, 0x0380      /* CLR_TMEM_CTR | CLR_PIPE_CTR | CLR_CMD_CTR */
    sw      $t1, 0x0C($t0)          /* DPC_STATUS */

    /* Run all 5 RSP entry points via IMEM[0x000] `j entry; nop` trampoline + SP_PC=0:
     * entries = 0x020, 0x0A0, 0x120, 0x1A0, 0x220 */
    ori     $s3, $zero, 0x0020      /* first entry PC = 0x020 */
    ori     $s4, $zero, 0x02A0      /* end PC = 0x2A0 */
    ori     $s5, $s1, 0x1000        /* IMEM base 0xA400_1000 */
.Lrsp_run_loop:
    srl     $t0, $s3, 2
    lui     $t1, 0x0800             /* J opcode */
    or      $t0, $t0, $t1
    sw      $t0, 0($s5)             /* IMEM[0x000] = j entry */
    sw      $zero, 4($s5)           /* IMEM[0x004] = nop */
    sw      $zero, 0($s2)           /* SP_PC = 0 */
    ori     $t0, $zero, 0x0005      /* CLEAR_HALT | CLEAR_BROKE */
    sw      $t0, 0x10($s0)
    ori     $t1, $zero, 0xFFFF      /* bounded poll */
.Lrsp_halt_w:
    lw      $t2, 0x10($s0)
    andi    $t2, $t2, 1
    bne     $t2, $zero, .Lrsp_halted
    addiu   $t1, $t1, -1
    bne     $t1, $zero, .Lrsp_halt_w
    nop
.Lrsp_halted:
    ori     $t0, $zero, 0x00AE      /* SET_HALT | clear flags */
    sw      $t0, 0x10($s0)
    addiu   $s3, $s3, 0x0080
    bne     $s3, $s4, .Lrsp_run_loop
    nop

    /* Read back 18 result words from DMEM 0xA400_0400..0xA400_0444:
     *   4403 (8): [0..7]   (0x400..0x41C)
     *   4404 (4): [8..11]  (0x420..0x42C)
     *   4405 (6): [12..17] (0x430..0x444)
     */
    ori     $t0, $s1, 0x0400
    ori     $t1, $zero, 18
.Lrsp_read_res:
    lw      $t2, 0($t0)
    save32  $t2
    addiu   $t0, $t0, 4
    addiu   $t1, $t1, -1
    bne     $t1, $zero, .Lrsp_read_res
    nop

    /* =====================================================================
     * 4406 (8): SI DMA PIF->RDRAM at 0x1FC0_07C4 and 0x1FC0_07B0 (PIF ROM lockout)
     * Hardware-safe: PIF byte 63 == 0x00 (zero Joybus commands); PIF zeroed after.
     * ===================================================================== */
    lui     $s0, 0xA480             /* SI registers */
    load32  $s1, 0xA0245200         /* uncached 64B source buffer */
    load32  $s2, 0xA0245300         /* uncached 64B dest buffer */

    /* Populate source words 0..14 = 0xAA000000..0xAA00000E, word 15 = 0 */
    load32  $t0, 0xAA000000
    or      $t1, $zero, $zero
    ori     $t2, $zero, 15
.Lsi_seed_src:
    sll     $t3, $t1, 2
    addu    $t3, $s1, $t3
    addu    $t4, $t0, $t1
    sw      $t4, 0($t3)
    addiu   $t1, $t1, 1
    bne     $t1, $t2, .Lsi_seed_src
    nop
    sw      $zero, 60($s1)          /* word 15 = 0x0000_0000 (PIF ctrl byte 0x3F = 0!) */

    /* Wait SI idle + ack, then WR64B to 0x1FC0_07C0 */
    bal     .Lsi_wait_idle
    nop
    sw      $zero, 0x18($s0)        /* ack SI_STATUS */
    load32  $t0, 0x00245200
    sw      $t0, 0x00($s0)          /* SI_DRAM_ADDR */
    load32  $t0, 0x1FC007C0
    sw      $t0, 0x10($s0)          /* SI_PIF_ADDR_WR64B */
    bal     .Lsi_wait_idle
    nop
    sw      $zero, 0x18($s0)

    /* Sub1: RD64B from 0x1FC0_07C4 (PIF RAM block) */
    bal     .Lsi_fill_dst_sentinel
    nop
    load32  $t0, 0x00245300
    sw      $t0, 0x00($s0)
    load32  $t0, 0x1FC007C4
    sw      $t0, 0x04($s0)          /* SI_PIF_ADDR_RD64B */
    bal     .Lsi_wait_idle
    nop
    sw      $zero, 0x18($s0)
    lw      $t0, 0($s2)             /* dst[0] */
    lw      $t1, 4($s2)             /* dst[1] */
    lw      $t2, 56($s2)            /* dst[14] */
    lw      $t3, 60($s2)            /* dst[15] */
    save32  $t0
    save32  $t1
    save32  $t2
    save32  $t3

    /* Sub2: RD64B from 0x1FC0_07B0 (locked-out PIF ROM -> 0) */
    bal     .Lsi_fill_dst_sentinel
    nop
    load32  $t0, 0x00245300
    sw      $t0, 0x00($s0)
    load32  $t0, 0x1FC007B0
    sw      $t0, 0x04($s0)          /* SI_PIF_ADDR_RD64B */
    bal     .Lsi_wait_idle
    nop
    sw      $zero, 0x18($s0)
    lw      $t0, 0($s2)             /* dst[0] */
    lw      $t1, 16($s2)            /* dst[4] */
    lw      $t2, 56($s2)            /* dst[14] */
    lw      $t3, 60($s2)            /* dst[15] */
    save32  $t0
    save32  $t1
    save32  $t2
    save32  $t3

    /* Restore PIF RAM to all zeroes cleanly */
    or      $t1, $zero, $zero
    ori     $t2, $zero, 16
.Lsi_zero_src:
    sll     $t3, $t1, 2
    addu    $t3, $s1, $t3
    sw      $zero, 0($t3)
    addiu   $t1, $t1, 1
    bne     $t1, $t2, .Lsi_zero_src
    nop
    load32  $t0, 0x00245200
    sw      $t0, 0x00($s0)
    load32  $t0, 0x1FC007C0
    sw      $t0, 0x10($s0)
    bal     .Lsi_wait_idle
    nop
    sw      $zero, 0x18($s0)

    /* =====================================================================
     * 4407 (6): PI_RD_LEN (RDRAM -> safe cart scratch 0x13E0_0000)
     * Lengths 0 (1B), 1 (2B), 7 (8B) from aligned RDRAM 0x0024_5100.
     * ===================================================================== */
    lui     $s0, 0xA460             /* PI registers */
    load32  $s1, 0xA0245100
    load32  $t0, 0x11223344
    sw      $t0, 0($s1)
    load32  $t0, 0x55667788
    sw      $t0, 4($s1)

    /* len = 0 (1 byte) */
    ori     $s2, $zero, 0
    bal     .Lpi_rd_once
    nop
    /* len = 1 (2 bytes) */
    ori     $s2, $zero, 1
    bal     .Lpi_rd_once
    nop
    /* len = 7 (8 bytes) */
    ori     $s2, $zero, 7
    bal     .Lpi_rd_once
    nop

    /* =====================================================================
     * 4408 (8): BC1F/T/FL/TL preserving FCSR.Cause
     * ===================================================================== */
    test_bc1_cause 0, 0, .L4408_0   /* BC1F  C=0 (taken) */
    test_bc1_cause 1, 0, .L4408_1   /* BC1F  C=1 (not taken) */
    test_bc1_cause 0, 1, .L4408_2   /* BC1T  C=0 (not taken) */
    test_bc1_cause 1, 1, .L4408_3   /* BC1T  C=1 (taken) */
    test_bc1_cause 0, 2, .L4408_4   /* BC1FL C=0 (taken) */
    test_bc1_cause 1, 2, .L4408_5   /* BC1FL C=1 (not taken, DS nullified) */
    test_bc1_cause 0, 3, .L4408_6   /* BC1TL C=0 (not taken, DS nullified) */
    test_bc1_cause 1, 3, .L4408_7   /* BC1TL C=1 (taken) */
    ctc1    $zero, $31
    nop
    nop

    /* =====================================================================
     * 4409 (12): Dual-cause O|I trap handler suppressing disabled sticky flags
     * Ops: MUL.S, ADD.S, DIV.S, CVT.S.D, MUL.D, BD=1 MUL.S (+ pre-Flags.V)
     * Masks: Enable.O=1 (0x01000200) and Enable.I=1 (0x01000080)
     * ===================================================================== */
    /* MUL.S: max_s * 2.0f */
    load32  $t0, 0x7F7FFFFF
    load32  $t1, 0x40000000
    mtc1    $t0, $f2
    mtc1    $t1, $f4
    test_oi_trap 0x01000200, .L4409_0, mul.s $f6, $f2, $f4
    test_oi_trap 0x01000080, .L4409_1, mul.s $f6, $f2, $f4

    /* ADD.S: max_s + max_s */
    test_oi_trap 0x01000200, .L4409_2, add.s $f6, $f2, $f2
    test_oi_trap 0x01000080, .L4409_3, add.s $f6, $f2, $f2

    /* DIV.S: max_s / 0.5f */
    load32  $t1, 0x3F000000
    mtc1    $t1, $f4
    test_oi_trap 0x01000200, .L4409_4, div.s $f6, $f2, $f4
    test_oi_trap 0x01000080, .L4409_5, div.s $f6, $f2, $f4

    /* CVT.S.D: 2^128 (0x47F00000_00000000) */
    load64  $t0, 0x47F00000, 0x00000000
    dmtc1   $t0, $f2
    test_oi_trap 0x01000200, .L4409_6, cvt.s.d $f6, $f2
    test_oi_trap 0x01000080, .L4409_7, cvt.s.d $f6, $f2

    /* MUL.D: max_d * 2.0 */
    load64  $t0, 0x7FEFFFFF, 0xFFFFFFFF
    load64  $t1, 0x40000000, 0x00000000
    dmtc1   $t0, $f2
    dmtc1   $t1, $f4
    test_oi_trap 0x01000200, .L4409_8, mul.d $f6, $f2, $f4
    test_oi_trap 0x01000080, .L4409_9, mul.d $f6, $f2, $f4

    /* BD=1 MUL.S with pre-existing Flags.V=1 (0x40) */
    load32  $t0, 0x7F7FFFFF
    load32  $t1, 0x40000000
    mtc1    $t0, $f2
    mtc1    $t1, $f4

    ctc1    $zero, $31
    nop
    nop
    load32  $t8, 0x01000240         /* FS=1, En.O=1, Flags.V=1 */
    ctc1    $t8, $31
    nop
    nop
    diag_arm .L4409_10
    beq     $zero, $zero, .L4409_10
    mul.s   $f6, $f2, $f4
.L4409_10:
    diag_disarm
    lw      $t0, 0x1C($s7)
    save32  $t0

    ctc1    $zero, $31
    nop
    nop
    load32  $t8, 0x010000C0         /* FS=1, En.I=1, Flags.V=1 */
    ctc1    $t8, $31
    nop
    nop
    diag_arm .L4409_11
    beq     $zero, $zero, .L4409_11
    mul.s   $f6, $f2, $f4
.L4409_11:
    diag_disarm
    lw      $t0, 0x1C($s7)
    save32  $t0

    ctc1    $zero, $31
    nop
    nop

    /* =====================================================================
     * 4410 (12): SUB.S exp=10, FS=1 exact cancellation with EN=0/U/I
     * x = (10 << 23) | 0x00123456 = 0x05123456; FS=1; RM=RP(2) & RM=RM(3)
     * ===================================================================== */
    load32  $t0, 0x05123456
    mtc1    $t0, $f2
    test_cancel_s 0x01000002, .L4410_0   /* RP, EN=0 */
    test_cancel_s 0x01000102, .L4410_1   /* RP, EN=U */
    test_cancel_s 0x01000082, .L4410_2   /* RP, EN=I */
    test_cancel_s 0x01000003, .L4410_3   /* RM, EN=0 */
    test_cancel_s 0x01000103, .L4410_4   /* RM, EN=U */
    test_cancel_s 0x01000083, .L4410_5   /* RM, EN=I */
    ctc1    $zero, $31
    nop
    nop

    /* =====================================================================
     * 4411 (4): Config ($16) 4-bit EP writable mask with BE=1, K0=3
     * Always keeps BE=1, K0=3 (cached) and restores saved Config immediately.
     * ===================================================================== */
    lw      $s0, 40($sp)            /* saved_config */
    save32  $s0

    /* 1. Write 0xFFFF_FFFB (EP=0xF, BE=1, CU=1, K0=3) */
    load32  $t0, 0xFFFFFFFB
    mtc0    $t0, $16
    nop
    nop
    nop
    mfc0    $t1, $16
    mtc0    $s0, $16
    nop
    nop
    nop
    save32  $t1

    /* 2. Write 0x0C00_8003 (EP=0xC, BE=1, CU=0, K0=3) */
    load32  $t0, 0x0C008003
    mtc0    $t0, $16
    nop
    nop
    nop
    mfc0    $t1, $16
    mtc0    $s0, $16
    nop
    nop
    nop
    save32  $t1

    /* 3. Write 0x0000_8003 (EP=0x0, BE=1, CU=0, K0=3) */
    load32  $t0, 0x00008003
    mtc0    $t0, $16
    nop
    nop
    nop
    mfc0    $t1, $16
    mtc0    $s0, $16
    nop
    nop
    nop
    save32  $t1

    /* =====================================================================
     * 4412 (6): KX=0 bit-31=0 non-zero upper bits raising TLBL Refill
     * Status = 0x3400_0000 (KX=0)
     * ===================================================================== */
    lui     $t0, 0x3400
    mtc0    $t0, $12
    nop
    nop
    nop

    /* 1. 0x9000_0000_0024_9000 */
    load64  $s1, 0x90000000, 0x00249000
    diag_arm .L4412_rec1
    ld      $t1, 0($s1)
.L4412_rec1:
    diag_disarm
    pack_exc_basic $t2
    lw      $t3, 0x18($s7)          /* first_badvaddr_lo */
    save32  $t2
    save32  $t3

    /* 2. 0xC000_0000_0000_0000 */
    load64  $s1, 0xC0000000, 0x00000000
    diag_arm .L4412_rec2
    ld      $t1, 0($s1)
.L4412_rec2:
    diag_disarm
    pack_exc_basic $t2
    lw      $t3, 0x18($s7)
    save32  $t2
    save32  $t3

    /* 3. 0x0000_0001_0000_0000 */
    load64  $s1, 0x00000001, 0x00000000
    diag_arm .L4412_rec3
    ld      $t1, 0($s1)
.L4412_rec3:
    diag_disarm
    pack_exc_basic $t2
    lw      $t3, 0x18($s7)
    save32  $t2
    save32  $t3

    /* =====================================================================
     * 4413 (8): BLTZAL/BGEZALL/BLTZALL/BGEZAL $ra & LWL/LWR/LDL/LDR BadVAddr
     * ===================================================================== */
    or      $s5, $ra, $zero         /* preserve return address! */
    test_ra_branch 0x10, .L4413_0   /* BLTZAL  $ra */
    test_ra_branch 0x13, .L4413_1   /* BGEZALL $ra */
    test_ra_branch 0x12, .L4413_2   /* BLTZALL $ra */
    test_ra_branch 0x11, .L4413_3   /* BGEZAL  $ra */
    or      $ra, $s5, $zero         /* restore $ra */

    load32  $s1, 0x00400003
    diag_arm .L4413_lwl
    lwl     $t1, 0($s1)
.L4413_lwl:
    diag_disarm
    lw      $t2, 0x18($s7)
    save32  $t2

    diag_arm .L4413_lwr
    lwr     $t1, 0($s1)
.L4413_lwr:
    diag_disarm
    lw      $t2, 0x18($s7)
    save32  $t2

    diag_arm .L4413_ldl
    ldl     $t1, 0($s1)
.L4413_ldl:
    diag_disarm
    lw      $t2, 0x18($s7)
    save32  $t2

    diag_arm .L4413_ldr
    ldr     $t1, 0($s1)
.L4413_ldr:
    diag_disarm
    lw      $t2, 0x18($s7)
    save32  $t2

    /* =====================================================================
     * Full Clean Teardown (mandatory before n64p_finish() on real N64!)
     * ===================================================================== */
    /* 1. Clear FCSR, PageMask, Wired, EntryHi, and unmap all 32 TLB slots */
    ctc1    $zero, $31
    mtc0    $zero, $5               /* PageMask = 0 */
    mtc0    $zero, $6               /* Wired = 0 */
    lui     $t8, 0x8000
    mtc0    $t8, $10                /* EntryHi = unmatchable KSEG0 */
    mtc0    $zero, $2               /* EntryLo0 = 0 */
    mtc0    $zero, $3               /* EntryLo1 = 0 */
    or      $t1, $zero, $zero
    ori     $t2, $zero, 32
.Lsil_tlb_clr:
    mtc0    $t1, $0
    nop
    nop
    tlbwi
    nop
    nop
    addiu   $t1, $t1, 1
    bne     $t1, $t2, .Lsil_tlb_clr
    nop
    mtc0    $zero, $0
    mtc0    $zero, $10              /* EntryHi = 0 */

    /* 2. Halt RSP cleanly & clear pending MI / SI / PI interrupts */
    lui     $t0, 0xA404
    ori     $t1, $zero, 0x2AAE
    sw      $t1, 0x10($t0)          /* SP_STATUS = SET_HALT | clear all */
    lui     $t0, 0xA480
    sw      $zero, 0x18($t0)        /* ack SI_STATUS */
    lui     $t0, 0xA460
    ori     $t1, $zero, 3
    sw      $t1, 0x10($t0)          /* PI_STATUS = RESET | CLR_INTR */
    lui     $t0, 0xA430
    ori     $t1, $zero, 0x0555
    sw      $t1, 0x0C($t0)          /* MI_INTR_MASK clear all */

    /* 3. Restore original Config & Status */
    lw      $t0, 40($sp)
    mtc0    $t0, $16
    lw      $t0, 36($sp)
    mtc0    $t0, $12
    nop
    nop
    nop

    /* 4. Restore original 3 exception vectors & sync caches */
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

    /* 5. Zero uncached ExcDiag */
    or      $t0, $s7, $zero
    ori     $t1, $zero, 16
.Lsil_diag_clr:
    sw      $zero, 0($t0)
    addiu   $t0, $t0, 4
    addiu   $t1, $t1, -1
    bne     $t1, $zero, .Lsil_diag_clr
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
 * Local bounded-poll helpers (called via BAL; preserves $a0, $s0..$s7)
 * ========================================================================= */
.Lsi_wait_idle:
    lui     $t8, 0x0002             /* 131072 iterations */
.Lsi_wait_lp:
    lw      $t9, 0x18($s0)          /* SI_STATUS */
    andi    $t9, $t9, 3
    beq     $t9, $zero, .Lsi_wait_ok
    addiu   $t8, $t8, -1
    bne     $t8, $zero, .Lsi_wait_lp
    nop
.Lsi_wait_ok:
    jr      $ra
    nop

.Lsi_fill_dst_sentinel:
    load32  $t8, 0xDEADBEEF
    or      $t9, $zero, $zero
    ori     $t7, $zero, 16
.Lsi_fill_lp:
    sll     $t6, $t9, 2
    addu    $t6, $s2, $t6
    sw      $t8, 0($t6)
    addiu   $t9, $t9, 1
    bne     $t9, $t7, .Lsi_fill_lp
    nop
    jr      $ra
    nop

.Lpi_wait_idle:
    lui     $t8, 0x0002             /* 131072 iterations */
.Lpi_wait_lp:
    lw      $t9, 0x10($s0)          /* PI_STATUS */
    andi    $t9, $t9, 3
    beq     $t9, $zero, .Lpi_wait_ok
    addiu   $t8, $t8, -1
    bne     $t8, $zero, .Lpi_wait_lp
    nop
.Lpi_wait_ok:
    jr      $ra
    nop

/* Issue one PI_RD_LEN of length $s2 from 0x0024_5100 -> safe scratch 0x13E0_0000 */
.Lpi_rd_once:
    or      $s6, $ra, $zero
    bal     .Lpi_wait_idle
    nop
    ori     $t0, $zero, 2
    sw      $t0, 0x10($s0)          /* ack PI_STATUS */
    load32  $t0, 0x00245100
    sw      $t0, 0x00($s0)          /* PI_DRAM_ADDR */
    load32  $t0, 0x13E00000
    sw      $t0, 0x04($s0)          /* PI_CART_ADDR (safe scratch!) */
    sw      $s2, 0x08($s0)          /* PI_RD_LEN */
    bal     .Lpi_wait_idle
    nop
    ori     $t0, $zero, 2
    sw      $t0, 0x10($s0)          /* ack PI_STATUS */
    lw      $t0, 0x00($s0)          /* readback PI_DRAM_ADDR */
    lw      $t1, 0x04($s0)          /* readback PI_CART_ADDR */
    save32  $t0
    save32  $t1
    jr      $s6
    nop

/* =========================================================================
 * Local 3-vector exception trampoline & handler (uses ONLY $k0, $k1, ExcDiag)
 * ========================================================================= */
    .balign 4
.Lsil_trampoline:
    j       .Lsil_handler
    ori     $k0, $zero, 2           /* 0x8000_0000: TLB Refill */
    ori     $k0, $zero, 3           /* 0x8000_0080: XTLB Refill */
    ori     $k0, $zero, 1           /* 0x8000_0180: General Exception */

.Lsil_handler:
    lui     $k1, 0xA03F
    ori     $k1, $k1, 0xE800
    sw      $k0, 0x24($k1)          /* scratch_vec */
    lw      $k0, 0x00($k1)          /* exc_count */
    bne     $k0, $zero, .Lsil_inc
    nop

    /* Capture FIRST exception state before touching any CP0/CP1 reg */
    lw      $k0, 0x24($k1)
    sw      $k0, 0x0C($k1)          /* first_vec */
    mfc0    $k0, $13
    sw      $k0, 0x10($k1)          /* first_cause */
    mfc0    $k0, $14
    sw      $k0, 0x14($k1)          /* first_epc */
    mfc0    $k0, $8
    sw      $k0, 0x18($k1)          /* first_badvaddr */
    cfc1    $k0, $31
    sw      $k0, 0x1C($k1)          /* first_fcsr */
    mfc0    $k0, $12
    sw      $k0, 0x20($k1)          /* first_status */

.Lsil_inc:
    lw      $k0, 0x00($k1)
    addiu   $k0, $k0, 1
    sw      $k0, 0x00($k1)
    lw      $k0, 0x08($k1)          /* recovery_pc */
    bne     $k0, $zero, .Lsil_eret
    nop
    mfc0    $k0, $14
    addiu   $k0, $k0, 4
.Lsil_eret:
    mtc0    $k0, $14
    nop
    nop
    nop
    eret
    nop

/* =========================================================================
 * Embedded RSP microcode image (168 words = 672 bytes, entries 0x020..0x29F)
 *   0x000: dynamic `j entry; nop` trampoline (SP_PC always starts at 0)
 *   0x020: 4403 Sub1 J(0x060) + BEQ($0,$0,+2) -> DMEM[0x400..0x404]
 *   0x0A0: 4403 Sub2 J(0x0E0) + JAL(0x0F8)    -> DMEM[0x408..0x410]
 *   0x120: 4403 Sub3 J(0x160) + JALR($4,$5)   -> DMEM[0x414..0x41C]
 *   0x1A0: 4404 MTC0 RO c5,c6,c10,c13         -> DMEM[0x420..0x42C]
 *   0x220: 4405 Undef SPECIAL functs          -> DMEM[0x430..0x444]
 * ========================================================================= */
    .balign 4
.Lrsp_imem_words:
    .word   0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000  /* 0x000 */
    .word   0x34010400, 0x34020000, 0x34030000, 0x08000018, 0x10000002, 0x34031111, 0x34032222, 0x34033333  /* 0x020 */
    .word   0x08000020, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000  /* 0x040 */
    .word   0x00021100, 0x34420001, 0x00021100, 0x34420002, 0x00021100, 0x34420003, 0x00000000, 0x00000000  /* 0x060 */
    .word   0xac220000, 0xac230004, 0x0000000d, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000  /* 0x080 */
    .word   0x34010408, 0x34020000, 0x34030000, 0x341f0000, 0x08000038, 0x0c00003e, 0x34031111, 0x00000000  /* 0x0a0 */
    .word   0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000  /* 0x0c0 */
    .word   0x34420010, 0x34032222, 0x08000040, 0x00000000, 0x00000000, 0x00000000, 0x34420002, 0x00000000  /* 0x0e0 */
    .word   0xac220000, 0xac3f0004, 0xac230008, 0x0000000d, 0x00000000, 0x00000000, 0x00000000, 0x00000000  /* 0x100 */
    .word   0x34010414, 0x34020000, 0x34030000, 0x34040000, 0x34050178, 0x08000058, 0x00a02009, 0x34031111  /* 0x120 */
    .word   0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000  /* 0x140 */
    .word   0x34420010, 0x34032222, 0x08000060, 0x00000000, 0x00000000, 0x00000000, 0x34420002, 0x00000000  /* 0x160 */
    .word   0xac220000, 0xac240004, 0xac230008, 0x0000000d, 0x00000000, 0x00000000, 0x00000000, 0x00000000  /* 0x180 */
    .word   0x34010420, 0x3c021234, 0x34425678, 0x40822800, 0x00000000, 0x40082800, 0xac280000, 0x40823000  /* 0x1a0 */
    .word   0x00000000, 0x40083000, 0xac280004, 0x40825000, 0x00000000, 0x40085000, 0xac280008, 0x40826800  /* 0x1c0 */
    .word   0x00000000, 0x40086800, 0xac28000c, 0x0000000d, 0x00000000, 0x00000000, 0x00000000, 0x00000000  /* 0x1e0 */
    .word   0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000  /* 0x200 */
    .word   0x34010430, 0x3c028765, 0x34424325, 0x3c031234, 0x34635673, 0x3c08aaaa, 0x35080001, 0x004341c1  /* 0x220 */
    .word   0xac280000, 0x3c08aaaa, 0x35080005, 0x004341c5, 0xac280004, 0x3c08aaaa, 0x3508000a, 0x004341ca  /* 0x240 */
    .word   0xac280008, 0x3c08aaaa, 0x35080010, 0x004341d0, 0xac28000c, 0x3c08aaaa, 0x35080018, 0x004341d8  /* 0x260 */
    .word   0xac280010, 0x3c08aaaa, 0x3508003f, 0x004341ff, 0xac280014, 0x0000000d, 0x00000000, 0x00000000  /* 0x280 */
probe_silicon_end:
    nop
