/*
 * Handwritten MIPS III Wave-3 silicon tie-breaker probe kernel
 * (`next_tiebreak4`, Preflight 4799, Case IDs 4700-4711, 99 words total).
 *
 * Targets the highest-signal COP1-Trap and PIF/SI disagreements from the
 * completed Wave 3 4-emulator differential fuzz sweeps (162 ROMs, 14,751 recs):
 *
 *   Part I — Wave 3 COP1 Traps & FPU Corners (40 words):
 *     - 4799 ( 1): Preflight magic "TB04" (0x54423034)
 *     - 4700 (10): Exact a-a small-exponent cancellation (SUB.S exp=1/25/26, SUB.D exp=57/58, FS=1)
 *     - 4701 ( 8): Dual-exception (O|I) FPE trap Flags non-leak (MUL.S/ADD.S/DIV.S/MUL.D/CVT.S.D + BD=1)
 *     - 4702 ( 8): IEEE-754 tininess before vs after rounding (FS=1/0: MUL.S, MUL.D, CVT.S.D)
 *     - 4703 ( 8): CVT.W.D / TRUNC.W.D / ROUND.W.D / CEIL.W.D at -2^31 - frac boundary
 *     - 4704 ( 6): BC1F / BC1T / BC1FL / BC1TL & MOV.S / ABS.S FCSR.Cause preservation
 *
 *   Part II — Wave 3 PIF/SI Hardware-Safe, No-Controller Corners (58 words):
 *     - 4705 (10): Safe PIF control bytes (0x40, 0x41, 0x20, 0x21, 0x80, 0x60) via WR64B+RD64B (ch1)
 *     - 4706 ( 8): Joybus execution timing (WR64B -> CPU LW before vs after RD64B) & back-to-back WR64B (ch1)
 *     - 4707 ( 8): Joybus TX high-bit markers (0x80, 0x40, 0xC0, 0x81, 0x41)
 *     - 4708 ( 8): Joybus oversized RX overflow, pre-seeded RX error bits (0x40/0x80/0xC0) & 0xFD reset (ch1)
 *     - 4709 ( 8): Direct CPU SB 0x7FF / SH 0x7FE / SB 0x7FC partial writes to PIF RAM (ch1)
 *     - 4710 ( 8): Direct CPU SW to PIF RAM & pure CPU-constructed Joybus frame (ch1)
 *     - 4711 ( 8): Unaligned SI_DRAM_ADDR (+1/+4/+5) on WR64B & RD64B (ctrl=0x00)
 *
 * Hardware-safe for physical N64 execution via SummerCart64 (`rom-write on`, `--controllers none`):
 *   - NEVER sets PIF control bit 0x10 (ROM lockout), 0x08 (terminate boot), or 0x02 (CIC challenge).
 *   - ZERO EEPROM commands or writes; all Joybus frames target disconnected ch1 (0x00 prefix) or markers.
 *   - All unaligned WR64B source buffers zero bytes 60..79 so PIF byte 63 is ALWAYS 0x00 under any alignment.
 *   - Bounded poll loops on all SI DMA/IO waits (never infinite spin).
 *   - Cleanly zeroes PIF RAM (ctrl=0x00), clears SI_STATUS/FCSR/MI/PI/SP, and restores Status, Config,
 *     and all 3 exception vectors (0x8000_0000 / 0x0080 / 0x0180 + cache sync) before returning.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_tiebreak4
    .globl probe_tiebreak4_end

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
    sw      $zero, 0x20($s7)        /* first_status */
    sw      $zero, 0x40($s7)        /* handler_flags = 0 */
    .endm

    .macro diag_disarm
    sw      $zero, 0x08($s7)
    sw      $zero, 0x40($s7)
    .endm

    .macro set_fcsr val
    load32  $t8, \val
    ctc1    $t8, $31
    nop
    nop
    .endm

    .macro clear_fcsr
    ctc1    $zero, $31
    nop
    nop
    .endm

/* =========================================================================
 * Entry: void probe_tiebreak4(uint32_t out[99]);
 * ========================================================================= */
probe_tiebreak4:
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
    la      $t3, .Ltb4_trampoline
    lw      $t8, 0($t3)             /* j .Ltb4_handler */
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

    /* $s7 = uncached ExcDiag base 0xA03F_E800 */
    load32  $s7, 0xA03FE800

    /* Deterministic COP0 Status = 0x3400_0000 (CU0=1, CU1=1, FR=1, BEV=0, IE=0) */
    lui     $t0, 0x3400
    mtc0    $t0, $12
    sw      $t0, 0x48($s7)
    sw      $zero, 0x40($s7)
    clear_fcsr
    nop

    /* =====================================================================
     * 4799 (1 word): Preflight magic "TB04" (0x54423034)
     * ===================================================================== */
    load32  $t0, 0x54423034
    save32  $t0

    /* =====================================================================
     * 4700 (10 words): Exact a - a small-exponent cancellation (w3_f25/f26)
     *   SUB.S exp=1, 25, 26; SUB.D exp=57, 58; FS=1; RM=RN/RP/RM; en=0/EN_U
     * ===================================================================== */
    /* 4700.0: SUB.S(exp=1, same) FS=1, RM=RN, en=0 -> FCSR */
    load32  $t0, 0x00812345
    mtc1    $t0, $f2
    mtc1    $t0, $f4
    set_fcsr 0x01000000
    diag_arm .L4700_0
    sub.s   $f6, $f2, $f4
.L4700_0:
    diag_disarm
    cfc1    $t1, $31
    nop
    save32  $t1
    clear_fcsr

    /* 4700.1 & 4700.2: SUB.S(exp=25, same) FS=1, RM=RP(2), en=0 -> [res, FCSR] */
    load32  $t0, 0x0C812345
    mtc1    $t0, $f2
    mtc1    $t0, $f4
    set_fcsr 0x01000002
    diag_arm .L4700_1
    sub.s   $f6, $f2, $f4
.L4700_1:
    diag_disarm
    mfc1    $t1, $f6
    cfc1    $t2, $31
    nop
    save32  $t1
    save32  $t2
    clear_fcsr

    /* 4700.3: SUB.S(exp=25, same) FS=1, RM=RM(3), en=0 -> res */
    set_fcsr 0x01000003
    diag_arm .L4700_3
    sub.s   $f6, $f2, $f4
.L4700_3:
    diag_disarm
    mfc1    $t1, $f6
    nop
    save32  $t1
    clear_fcsr

    /* 4700.4: SUB.S(exp=25, same) FS=1, RM=RP(2), en=EN_U(0x100) -> (exc<<16)|(res>>16) */
    load32  $t0, 0xDEADBEEF
    mtc1    $t0, $f6
    set_fcsr 0x01000102
    diag_arm .L4700_4
    sub.s   $f6, $f2, $f4
.L4700_4:
    diag_disarm
    lw      $t1, 0x00($s7)          /* exc_count */
    mfc1    $t2, $f6
    sll     $t1, $t1, 16
    srl     $t2, $t2, 16
    or      $t1, $t1, $t2
    save32  $t1
    clear_fcsr

    /* 4700.5: SUB.S(exp=26, same) FS=1, RM=RP(2), en=0 -> FCSR (boundary control!) */
    load32  $t0, 0x0D012345
    mtc1    $t0, $f2
    mtc1    $t0, $f4
    set_fcsr 0x01000002
    diag_arm .L4700_5
    sub.s   $f6, $f2, $f4
.L4700_5:
    diag_disarm
    cfc1    $t1, $31
    nop
    save32  $t1
    clear_fcsr

    /* 4700.6: SUB.D(exp=57, same) FS=1, RM=RN(0), en=0 -> FCSR */
    load64  $t0, 0x03912345, 0x6789ABC0
    dmtc1   $t0, $f2
    dmtc1   $t0, $f4
    set_fcsr 0x01000000
    diag_arm .L4700_6
    sub.d   $f6, $f2, $f4
.L4700_6:
    diag_disarm
    cfc1    $t1, $31
    nop
    save32  $t1
    clear_fcsr

    /* 4700.7: SUB.D(exp=57, same) FS=1, RM=RP(2), en=0 -> res_hi */
    set_fcsr 0x01000002
    diag_arm .L4700_7
    sub.d   $f6, $f2, $f4
.L4700_7:
    diag_disarm
    dmfc1   $t1, $f6
    dsrl32  $t1, $t1, 0
    save32  $t1
    clear_fcsr

    /* 4700.8: SUB.D(exp=57, same) FS=1, RM=RM(3), en=EN_U(0x100) -> res_hi */
    load64  $t3, 0xDEADBEEF, 0xCAFEBABE
    dmtc1   $t3, $f6
    set_fcsr 0x01000103
    diag_arm .L4700_8
    sub.d   $f6, $f2, $f4
.L4700_8:
    diag_disarm
    dmfc1   $t1, $f6
    dsrl32  $t1, $t1, 0
    save32  $t1
    clear_fcsr

    /* 4700.9: SUB.D(exp=58, same) FS=1, RM=RP(2), en=0 -> FCSR (boundary control!) */
    load64  $t0, 0x03A12345, 0x6789ABC0
    dmtc1   $t0, $f2
    dmtc1   $t0, $f4
    set_fcsr 0x01000002
    diag_arm .L4700_9
    sub.d   $f6, $f2, $f4
.L4700_9:
    diag_disarm
    cfc1    $t1, $31
    nop
    save32  $t1
    clear_fcsr

    /* =====================================================================
     * 4701 (8 words): Dual-exception (O|I) FPE trap Flags non-leak (w3_f01/f12/f76/f81)
     * ===================================================================== */
    /* 4701.0: MUL.S(MAX_N, 2.0) FS=1, EN_O=1, FL_V=1 -> post-trap FCSR */
    load32  $t0, 0x7F7FFFFF
    load32  $t1, 0x40000000
    mtc1    $t0, $f2
    mtc1    $t1, $f4
    set_fcsr 0x01000240
    diag_arm .L4701_0
    mul.s   $f6, $f2, $f4
.L4701_0:
    diag_disarm
    cfc1    $t2, $31
    nop
    save32  $t2
    clear_fcsr

    /* 4701.1: MUL.S(MAX_N, 2.0) FS=1, EN_I=1, FL_V=1 -> post-trap FCSR */
    set_fcsr 0x010000C0
    diag_arm .L4701_1
    mul.s   $f6, $f2, $f4
.L4701_1:
    diag_disarm
    cfc1    $t2, $31
    nop
    save32  $t2
    clear_fcsr

    /* 4701.2: ADD.S(MAX_N, MAX_N) FS=1, EN_O=1, FL=0 -> post-trap FCSR */
    mtc1    $t0, $f4
    set_fcsr 0x01000200
    diag_arm .L4701_2
    add.s   $f6, $f2, $f4
.L4701_2:
    diag_disarm
    cfc1    $t2, $31
    nop
    save32  $t2
    clear_fcsr

    /* 4701.3: DIV.S(MAX_N, 0.5) FS=1, EN_I=1, FL=0 -> post-trap FCSR */
    load32  $t1, 0x3F000000
    mtc1    $t1, $f4
    set_fcsr 0x01000080
    diag_arm .L4701_3
    div.s   $f6, $f2, $f4
.L4701_3:
    diag_disarm
    cfc1    $t2, $31
    nop
    save32  $t2
    clear_fcsr

    /* 4701.4: MUL.D(D_MAX_N, 2.0) FS=1, EN_O=1, FL=0 -> post-trap FCSR */
    load64  $t0, 0x7FEFFFFF, 0xFFFFFFFF
    load64  $t1, 0x40000000, 0x00000000
    dmtc1   $t0, $f2
    dmtc1   $t1, $f4
    set_fcsr 0x01000200
    diag_arm .L4701_4
    mul.d   $f6, $f2, $f4
.L4701_4:
    diag_disarm
    cfc1    $t2, $31
    nop
    save32  $t2
    clear_fcsr

    /* 4701.5: CVT.S.D(2^128) FS=1, EN_O=1, FL=0 -> post-trap FCSR */
    load64  $t0, 0x47F00000, 0x00000000
    dmtc1   $t0, $f2
    set_fcsr 0x01000200
    diag_arm .L4701_5
    cvt.s.d $f6, $f2
.L4701_5:
    diag_disarm
    cfc1    $t2, $31
    nop
    save32  $t2
    clear_fcsr

    /* 4701.6 & 4701.7: BEQ taken + delay slot MUL.S(MAX_N, 2.0) FS=1, EN_O=1 */
    load32  $t0, 0x7F7FFFFF
    load32  $t1, 0x40000000
    load32  $t2, 0xCAFEBABE
    mtc1    $t0, $f2
    mtc1    $t1, $f4
    mtc1    $t2, $f6
    set_fcsr 0x01000200
    diag_arm .L4701_6_rec
.L4701_6_br:
    beq     $zero, $zero, .L4701_6_tgt
    mul.s   $f6, $f2, $f4
.L4701_6_tgt:
    nop
.L4701_6_rec:
    diag_disarm
    cfc1    $t7, $31                /* post-trap FCSR */
    lw      $t3, 0x00($s7)          /* exc_count */
    lw      $t4, 0x10($s7)          /* first_cause */
    lw      $t5, 0x14($s7)          /* first_epc */
    la      $t6, .L4701_6_br
    xor     $t5, $t5, $t6
    sltiu   $t5, $t5, 1             /* epc_is_br (0 or 1) */
    srl     $t6, $t4, 31            /* BD bit */
    srl     $t4, $t4, 2
    andi    $t4, $t4, 0x1F          /* ExcCode */
    mfc1    $t8, $f6
    xor     $t8, $t8, $t2
    sltiu   $t8, $t8, 1             /* fd_unchanged (0 or 1) */
    sll     $t3, $t3, 28
    sll     $t6, $t6, 27
    sll     $t5, $t5, 26
    sll     $t4, $t4, 16
    or      $t3, $t3, $t6
    or      $t3, $t3, $t5
    or      $t3, $t3, $t4
    or      $t3, $t3, $t8
    save32  $t3
    save32  $t7
    clear_fcsr

    /* =====================================================================
     * 4702 (8 words): IEEE-754 tininess before vs after rounding (w3_f05/f21/f27)
     * ===================================================================== */
    /* 4702.0 & 4702.1: MUL.S(S_MIN_N, 1-1ulp) FS=1, RM=RN, en=0 -> [res, FCSR] */
    load32  $t0, 0x00800000
    load32  $t1, 0x3F7FFFFF
    mtc1    $t0, $f2
    mtc1    $t1, $f4
    set_fcsr 0x01000000
    diag_arm .L4702_0
    mul.s   $f6, $f2, $f4
.L4702_0:
    diag_disarm
    mfc1    $t2, $f6
    cfc1    $t3, $31
    nop
    save32  $t2
    save32  $t3
    clear_fcsr

    /* 4702.2: MUL.S(-S_MIN_N, 1-1ulp) FS=1, RM=RN, en=0 -> res */
    load32  $t0, 0x80800000
    mtc1    $t0, $f2
    set_fcsr 0x01000000
    diag_arm .L4702_2
    mul.s   $f6, $f2, $f4
.L4702_2:
    diag_disarm
    mfc1    $t2, $f6
    nop
    save32  $t2
    clear_fcsr

    /* 4702.3 & 4702.4: MUL.D(D_MIN_N, 1-1ulp) FS=1, RM=RN, en=0 -> [res_hi, FCSR] */
    load64  $t0, 0x00100000, 0x00000000
    load64  $t1, 0x3FEFFFFF, 0xFFFFFFFF
    dmtc1   $t0, $f2
    dmtc1   $t1, $f4
    set_fcsr 0x01000000
    diag_arm .L4702_3
    mul.d   $f6, $f2, $f4
.L4702_3:
    diag_disarm
    dmfc1   $t2, $f6
    dsrl32  $t2, $t2, 0
    cfc1    $t3, $31
    nop
    save32  $t2
    save32  $t3
    clear_fcsr

    /* 4702.5 & 4702.6: CVT.S.D(D_S_TINY1 = 2^-126 - 0.5*2^-149) FS=1, RM=RN -> [res, FCSR] */
    load64  $t0, 0x380FFFFF, 0xE0000000
    dmtc1   $t0, $f2
    set_fcsr 0x01000000
    diag_arm .L4702_5
    cvt.s.d $f6, $f2
.L4702_5:
    diag_disarm
    mfc1    $t2, $f6
    cfc1    $t3, $31
    nop
    save32  $t2
    save32  $t3
    clear_fcsr

    /* 4702.7: MUL.S(S_MIN_N, 1-1ulp) FS=0, RM=RN, en=0 -> (exc<<28)|(exccode<<16)|(res>>16) */
    load32  $t0, 0x00800000
    load32  $t1, 0x3F7FFFFF
    load32  $t2, 0xDEADBEEF
    mtc1    $t0, $f2
    mtc1    $t1, $f4
    mtc1    $t2, $f6
    set_fcsr 0x00000000
    diag_arm .L4702_7
    mul.s   $f6, $f2, $f4
.L4702_7:
    diag_disarm
    lw      $t3, 0x00($s7)          /* exc_count */
    lw      $t4, 0x10($s7)          /* first_cause */
    srl     $t4, $t4, 2
    andi    $t4, $t4, 0x1F
    mfc1    $t5, $f6
    sll     $t3, $t3, 28
    sll     $t4, $t4, 16
    srl     $t5, $t5, 16
    or      $t3, $t3, $t4
    or      $t3, $t3, $t5
    save32  $t3
    clear_fcsr

    /* =====================================================================
     * 4703 (8 words): CVT.W.D / TRUNC.W.D / ROUND.W.D / CEIL.W.D at -2^31 - frac
     *                 (w3_f46, w3_f61, w3_f62)
     * ===================================================================== */
    /* 4703.0 & 4703.1: CVT.W.D(-2^31 - 0.5) FS=1, RM=RN -> [res, (exc<<28)|FCSR] */
    load64  $t0, 0xC1E00000, 0x00100000
    load32  $t1, 0xDEADBEEF
    dmtc1   $t0, $f2
    mtc1    $t1, $f6
    set_fcsr 0x01000000
    diag_arm .L4703_0
    cvt.w.d $f6, $f2
.L4703_0:
    diag_disarm
    mfc1    $t2, $f6
    lw      $t3, 0x00($s7)
    sll     $t3, $t3, 28
    cfc1    $t4, $31
    nop
    or      $t3, $t3, $t4
    save32  $t2
    save32  $t3
    clear_fcsr

    /* 4703.2 & 4703.3: TRUNC.W.D(-2^31 - 1 + eps) FS=1, RM=RN -> [res, (exc<<28)|FCSR] */
    load64  $t0, 0xC1E00000, 0x001FFFFF
    dmtc1   $t0, $f2
    mtc1    $t1, $f6
    set_fcsr 0x01000000
    diag_arm .L4703_2
    trunc.w.d $f6, $f2
.L4703_2:
    diag_disarm
    mfc1    $t2, $f6
    lw      $t3, 0x00($s7)
    sll     $t3, $t3, 28
    cfc1    $t4, $31
    nop
    or      $t3, $t3, $t4
    save32  $t2
    save32  $t3
    clear_fcsr

    /* 4703.4 & 4703.5: ROUND.W.D(-2^31 - 0.5) FS=1, RM=RN -> [res, (exc<<28)|FCSR] */
    load64  $t0, 0xC1E00000, 0x00100000
    dmtc1   $t0, $f2
    mtc1    $t1, $f6
    set_fcsr 0x01000000
    diag_arm .L4703_4
    round.w.d $f6, $f2
.L4703_4:
    diag_disarm
    mfc1    $t2, $f6
    lw      $t3, 0x00($s7)
    sll     $t3, $t3, 28
    cfc1    $t4, $31
    nop
    or      $t3, $t3, $t4
    save32  $t2
    save32  $t3
    clear_fcsr

    /* 4703.6 & 4703.7: CEIL.W.D(-2^31 - 1 + eps) FS=1, RM=RN -> [res, (exc<<28)|FCSR] */
    load64  $t0, 0xC1E00000, 0x001FFFFF
    dmtc1   $t0, $f2
    mtc1    $t1, $f6
    set_fcsr 0x01000000
    diag_arm .L4703_6
    ceil.w.d $f6, $f2
.L4703_6:
    diag_disarm
    mfc1    $t2, $f6
    lw      $t3, 0x00($s7)
    sll     $t3, $t3, 28
    cfc1    $t4, $31
    nop
    or      $t3, $t3, $t4
    save32  $t2
    save32  $t3
    clear_fcsr

    /* =====================================================================
     * 4704 (6 words): BC1F / BC1T / BC1FL / BC1TL & MOV.S / ABS.S FCSR.Cause
     *                 preservation vs clearing (w3_f11)
     * ===================================================================== */
    /* 4704.0: Cause=0x1F000, C=0 -> BC1F (taken) -> post-FCSR */
    set_fcsr 0x0101F044
    bc1f    .L4704_0
    nop
.L4704_0:
    cfc1    $t0, $31
    nop
    save32  $t0
    clear_fcsr

    /* 4704.1: Cause=0x1F000, C=0 -> BC1T (untaken) -> post-FCSR */
    set_fcsr 0x0101F044
    bc1t    .L4704_1
    nop
.L4704_1:
    cfc1    $t0, $31
    nop
    save32  $t0
    clear_fcsr

    /* 4704.2: Cause=0x05000, C=1 -> BC1TL (taken) -> post-FCSR */
    set_fcsr 0x01805044
    bc1tl   .L4704_2
    nop
.L4704_2:
    cfc1    $t0, $31
    nop
    save32  $t0
    clear_fcsr

    /* 4704.3: Cause=0x08000, C=0 -> BC1TL (untaken/nullified) -> post-FCSR */
    set_fcsr 0x01008044
    bc1tl   .L4704_3
    nop
.L4704_3:
    cfc1    $t0, $31
    nop
    save32  $t0
    clear_fcsr

    /* 4704.4: Cause=0x1F000, C=1 -> MOV.S(1.0) -> post-FCSR */
    load32  $t1, 0x3F800000
    mtc1    $t1, $f2
    set_fcsr 0x0181F008
    mov.s   $f4, $f2
    cfc1    $t0, $31
    nop
    save32  $t0
    clear_fcsr

    /* 4704.5: Cause=0x1F000, C=1 -> ABS.S(1.0) -> post-FCSR */
    set_fcsr 0x0181F008
    abs.s   $f4, $f2
    cfc1    $t0, $31
    nop
    save32  $t0
    clear_fcsr

    /* =====================================================================
     * Part II: PIF / SI Hardware-Safe Corners (4705..4711, --controllers none)
     *   $s0 = 0xA480_0000 (SI MMIO base)
     *   $s1 = 0xBFC0_07C0 (PIF RAM uncached base)
     *   $s2 = 0xA026_0000 (uncached TX 64B RDRAM buffer, phys 0x0026_0000)
     *   $s3 = 0xA026_0100 (uncached RX 64B RDRAM buffer, phys 0x0026_0100)
     * ===================================================================== */
    lui     $s0, 0xA480
    load32  $s1, 0xBFC007C0
    load32  $s2, 0xA0260000
    load32  $s3, 0xA0260100

    /* Clean initial PIF state */
    bal     .Lpif_clear_zero
    nop

    /* =====================================================================
     * 4705 (10 words): Safe PIF control bytes (0x40, 0x41, 0x20, 0x21, 0x80, 0x60)
     *                  via WR64B + RD64B on ch1 INFO (w3_p37, w3_p38)
     * ===================================================================== */
    /* 4705.0 & 4705.1: ctrl=0x40 (fill 0x77) -> RD64B [w0, w15] */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x77
    ori     $a2, $zero, 0x40
    bal     .Lpif_xchg_ch1
    nop
    lw      $t0, 0($s3)
    lw      $t1, 60($s3)
    save32  $t0
    save32  $t1

    /* 4705.2 & 4705.3: ctrl=0x41 (fill 0x77) -> RD64B [w0, w15] */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x77
    ori     $a2, $zero, 0x41
    bal     .Lpif_xchg_ch1
    nop
    lw      $t0, 0($s3)
    lw      $t1, 60($s3)
    save32  $t0
    save32  $t1

    /* 4705.4: ctrl=0x20 (fill 0x22) -> RD64B w15 */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x22
    ori     $a2, $zero, 0x20
    bal     .Lpif_xchg_ch1
    nop
    lw      $t1, 60($s3)
    save32  $t1

    /* 4705.5 & 4705.6: ctrl=0x21 (fill 0x22) -> RD64B [w0, w15] */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x22
    ori     $a2, $zero, 0x21
    bal     .Lpif_xchg_ch1
    nop
    lw      $t0, 0($s3)
    lw      $t1, 60($s3)
    save32  $t0
    save32  $t1

    /* 4705.7: ctrl=0x80 (fill 0x22) -> RD64B w0 */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x22
    ori     $a2, $zero, 0x80
    bal     .Lpif_xchg_ch1
    nop
    lw      $t0, 0($s3)
    save32  $t0

    /* 4705.8: ctrl=0xC1 (0x80|0x40|0x01, fill 0x77) -> RD64B w15 */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x77
    ori     $a2, $zero, 0xC1
    bal     .Lpif_xchg_ch1
    nop
    lw      $t1, 60($s3)
    save32  $t1

    /* 4705.9: ctrl=0x60 (0x40|0x20, fill 0x77) -> RD64B w15 */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x77
    ori     $a2, $zero, 0x60
    bal     .Lpif_xchg_ch1
    nop
    lw      $t1, 60($s3)
    save32  $t1

    /* =====================================================================
     * 4706 (8 words): Joybus execution timing (WR64B -> CPU LW BEFORE vs AFTER RD64B)
     *                 & back-to-back WR64B (w3_p44, w3_p43) on ch1 INFO
     * ===================================================================== */
    /* 4706.0..4: WR64B(ch1 INFO, ctrl=0x01, fill=0xFF) -> CPU LW -> RD64B -> 2nd RD64B */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0xFF
    ori     $a2, $zero, 0x01
    bal     .Lpif_prep_ch1
    nop
    bal     .Lpif_wr64b
    nop
    /* Immediate CPU LW BEFORE RD64B! */
    bal     .Lsi_wait_idle
    nop
    lw      $t0, 0($s1)
    bal     .Lsi_wait_idle
    nop
    lw      $t1, 60($s1)
    save32  $t0                     /* 4706.0: CPU LW w0 before RD64B */
    save32  $t1                     /* 4706.1: CPU LW w15 before RD64B */
    /* Now 1st RD64B */
    bal     .Lpif_rd64b
    nop
    lw      $t0, 0($s3)
    lw      $t1, 60($s3)
    save32  $t0                     /* 4706.2: 1st RD64B w0 */
    save32  $t1                     /* 4706.3: 1st RD64B w15 */
    /* 4706.4: WR64B(ch1 INFO, ctrl=0x40, fill=0x77) -> immediate CPU LW w0 BEFORE RD64B */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x77
    ori     $a2, $zero, 0x40
    bal     .Lpif_prep_ch1
    nop
    bal     .Lpif_wr64b
    nop
    bal     .Lsi_wait_idle
    nop
    lw      $t0, 0($s1)
    save32  $t0                     /* 4706.4: CPU LW w0 after WR64B(ctrl=0x40) */

    /* 4706.5 & 4706.6: Back-to-back WR64B #1 (ctrl=0x01, fill=0x11) -> WR64B #2 (ctrl=0x00, fill=0x22) -> RD64B */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x11
    ori     $a2, $zero, 0x01
    bal     .Lpif_prep_ch1
    nop
    bal     .Lpif_wr64b
    nop
    ori     $a1, $zero, 0x22
    ori     $a2, $zero, 0x00
    bal     .Lpif_prep_ch1
    nop
    bal     .Lpif_wr64b
    nop
    bal     .Lpif_rd64b
    nop
    lw      $t0, 0($s3)
    lw      $t1, 60($s3)
    save32  $t0                     /* 4706.5: B2B (0x01 -> 0x00) RD64B w0 */
    save32  $t1                     /* 4706.6: B2B (0x01 -> 0x00) RD64B w15 */

    /* 4706.7: Back-to-back WR64B #1 (ctrl=0x01, fill=0x11) -> WR64B #2 (ctrl=0x40, fill=0x22) -> RD64B w0 */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x11
    ori     $a2, $zero, 0x01
    bal     .Lpif_prep_ch1
    nop
    bal     .Lpif_wr64b
    nop
    ori     $a1, $zero, 0x22
    ori     $a2, $zero, 0x40
    bal     .Lpif_prep_ch1
    nop
    bal     .Lpif_wr64b
    nop
    bal     .Lpif_rd64b
    nop
    lw      $t0, 0($s3)
    save32  $t0                     /* 4706.7: B2B (0x01 -> 0x40) RD64B w0 */

    /* =====================================================================
     * 4707 (8 words): Joybus TX high-bit markers (0x80, 0x40, 0xC0, 0x81, 0x41)
     *                 (w3_p06)
     * ===================================================================== */
    /* 4707.0: [0x80, 0xFE, 0, ...] ctrl=0x01 -> RD64B w0 */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x00
    ori     $a2, $zero, 0x01
    bal     .Lpif_fill_tx
    nop
    load32  $t0, 0x80FE0000
    sw      $t0, 0($s2)
    bal     .Lpif_wr_rd
    nop
    lw      $t0, 0($s3)
    save32  $t0

    /* 4707.1: [0x40, 0xFE, 0, ...] ctrl=0x01 -> RD64B w0 */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x00
    ori     $a2, $zero, 0x01
    bal     .Lpif_fill_tx
    nop
    load32  $t0, 0x40FE0000
    sw      $t0, 0($s2)
    bal     .Lpif_wr_rd
    nop
    lw      $t0, 0($s3)
    save32  $t0

    /* 4707.2: [0xC0, 0xFE, 0, ...] ctrl=0x01 -> RD64B w0 */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x00
    ori     $a2, $zero, 0x01
    bal     .Lpif_fill_tx
    nop
    load32  $t0, 0xC0FE0000
    sw      $t0, 0($s2)
    bal     .Lpif_wr_rd
    nop
    lw      $t0, 0($s3)
    save32  $t0

    /* 4707.3: [0x80, 0x03, 0x00, 0xAA, 0xBB, 0xCC, 0xFE] ctrl=0x01 -> RD64B w1 */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x00
    ori     $a2, $zero, 0x01
    bal     .Lpif_fill_tx
    nop
    load32  $t0, 0x800300AA
    load32  $t1, 0xBBCCFE00
    sw      $t0, 0($s2)
    sw      $t1, 4($s2)
    bal     .Lpif_wr_rd
    nop
    lw      $t1, 4($s3)
    save32  $t1

    /* 4707.4 & 4707.5: [0x00, 0x80, 0x01, 0x03, 0x00, 0xAA, 0xBB, 0xCC, 0xFE] ctrl=0x01 -> RD64B [w0, w1] */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x00
    ori     $a2, $zero, 0x01
    bal     .Lpif_fill_tx
    nop
    load32  $t0, 0x00800103
    load32  $t1, 0x00AABBCC
    load32  $t2, 0xFE000000
    sw      $t0, 0($s2)
    sw      $t1, 4($s2)
    sw      $t2, 8($s2)
    bal     .Lpif_wr_rd
    nop
    lw      $t0, 0($s3)
    lw      $t1, 4($s3)
    save32  $t0
    save32  $t1

    /* 4707.6: [0x40, 0x01, 0x03, 0x00, 0xAA, 0xBB, 0xCC, 0xFE] ctrl=0x01 -> RD64B w1 */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x00
    ori     $a2, $zero, 0x01
    bal     .Lpif_fill_tx
    nop
    load32  $t0, 0x40010300
    load32  $t1, 0xAABBCCFE
    sw      $t0, 0($s2)
    sw      $t1, 4($s2)
    bal     .Lpif_wr_rd
    nop
    lw      $t1, 4($s3)
    save32  $t1

    /* 4707.7: [0x40, 0x03, 0x00, 0xAA, 0xBB, 0xCC, 0xFE] ctrl=0x01 -> RD64B w1 */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x00
    ori     $a2, $zero, 0x01
    bal     .Lpif_fill_tx
    nop
    load32  $t0, 0x400300AA
    load32  $t1, 0xBBCCFE00
    sw      $t0, 0($s2)
    sw      $t1, 4($s2)
    bal     .Lpif_wr_rd
    nop
    lw      $t1, 4($s3)
    save32  $t1

    /* =====================================================================
     * 4708 (8 words): Joybus oversized RX overflow, pre-seeded RX error bits,
     *                 & 0xFD reset marker (w3_p17, w3_p11, w3_p05) on ch1
     * ===================================================================== */
    /* 4708.0: [0x00, 0x01, 0x3E, 0x00, fill 0xA5] (end_off=65 > 63) -> RD64B w0 */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0xA5
    ori     $a2, $zero, 0x01
    bal     .Lpif_fill_tx
    nop
    load32  $t0, 0x00013E00
    sw      $t0, 0($s2)
    bal     .Lpif_wr_rd
    nop
    lw      $t0, 0($s3)
    save32  $t0

    /* 4708.1: [0x00, 0x01, 0x3C, 0x00, fill 0xA5] (end_off=63, exact fit) -> RD64B w0 */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0xA5
    ori     $a2, $zero, 0x01
    bal     .Lpif_fill_tx
    nop
    load32  $t0, 0x00013C00
    sw      $t0, 0($s2)
    bal     .Lpif_wr_rd
    nop
    lw      $t0, 0($s3)
    save32  $t0

    /* 4708.2: [0x00, 0x01, 0x3B, 0x00, fill 0xA5] (end_off=62) -> RD64B w0 */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0xA5
    ori     $a2, $zero, 0x01
    bal     .Lpif_fill_tx
    nop
    load32  $t0, 0x00013B00
    sw      $t0, 0($s2)
    bal     .Lpif_wr_rd
    nop
    lw      $t0, 0($s3)
    save32  $t0

    /* 4708.3: [0xFF]*58 + [0x01, 0x04, 0x01, 0xA5, 0xA5] (overflow at end) -> RD64B w14 */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0xFF
    ori     $a2, $zero, 0x01
    bal     .Lpif_fill_tx
    nop
    load32  $t0, 0xFFFF0104
    load32  $t1, 0x01A5A501
    sw      $t0, 56($s2)
    sw      $t1, 60($s2)
    bal     .Lpif_wr_rd
    nop
    lw      $t0, 56($s3)
    save32  $t0

    /* 4708.4: ch1 INFO pre-seeded rx=0x43 -> RD64B w0 */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x00
    ori     $a2, $zero, 0x01
    bal     .Lpif_fill_tx
    nop
    load32  $t0, 0x00014300
    load32  $t1, 0xAABBCCFE
    sw      $t0, 0($s2)
    sw      $t1, 4($s2)
    bal     .Lpif_wr_rd
    nop
    lw      $t0, 0($s3)
    save32  $t0

    /* 4708.5: [0x01, 0x3F, 0x00, fill 0xA5] (end_off=66 > 63 @ offset 0) -> RD64B w0 */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0xA5
    ori     $a2, $zero, 0x01
    bal     .Lpif_fill_tx
    nop
    load32  $t0, 0x013F00A5
    sw      $t0, 0($s2)
    bal     .Lpif_wr_rd
    nop
    lw      $t0, 0($s3)
    save32  $t0

    /* 4708.6: ch1 INFO pre-seeded rx=0xC3 -> RD64B w0 */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x00
    ori     $a2, $zero, 0x01
    bal     .Lpif_fill_tx
    nop
    load32  $t0, 0x0001C300
    load32  $t1, 0xAABBCCFE
    sw      $t0, 0($s2)
    sw      $t1, 4($s2)
    bal     .Lpif_wr_rd
    nop
    lw      $t0, 0($s3)
    save32  $t0

    /* 4708.7: [0xFD, 0x01, 0x03, 0x00, 0xAA, 0xBB, 0xCC, 0xFE] (0xFD reset ch0 -> ch1) -> RD64B w0 */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x00
    ori     $a2, $zero, 0x01
    bal     .Lpif_fill_tx
    nop
    load32  $t0, 0xFD010300
    load32  $t1, 0xAABBCCFE
    sw      $t0, 0($s2)
    sw      $t1, 4($s2)
    bal     .Lpif_wr_rd
    nop
    lw      $t0, 0($s3)
    save32  $t0

    /* =====================================================================
     * 4709 (8 words): Direct CPU SB 0x7FF / SH 0x7FE / SB 0x7FC partial writes
     *                 to PIF RAM (w3_p50, w3_p51) on ch1
     * ===================================================================== */
    /* 4709.0..3: Seed WR64B(ch1, ctrl=0, fill=0x33) -> CPU SB 0x01 to 0x7FF -> CPU LW -> RD64B */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x33
    ori     $a2, $zero, 0x00
    bal     .Lpif_prep_ch1
    nop
    bal     .Lpif_wr64b
    nop
    bal     .Lsi_wait_idle
    nop
    ori     $t0, $zero, 0x01
    sb      $t0, 63($s1)            /* CPU SB 0x01 -> 0xBFC0_07FF */
    bal     .Lsi_wait_idle
    nop
    lw      $t1, 60($s1)            /* 4709.0: CPU LW w15 */
    bal     .Lsi_wait_idle
    nop
    lw      $t2, 0($s1)             /* 4709.1: CPU LW w0 */
    save32  $t1
    save32  $t2
    bal     .Lpif_rd64b
    nop
    lw      $t1, 60($s3)            /* 4709.2: RD64B w15 */
    lw      $t2, 0($s3)             /* 4709.3: RD64B w0 */
    save32  $t1
    save32  $t2

    /* 4709.4 & 4709.5: Seed WR64B(ch1, ctrl=0, fill=0x33) -> CPU SH 0xAA01 to 0x7FE -> CPU LW & RD64B */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x33
    ori     $a2, $zero, 0x00
    bal     .Lpif_prep_ch1
    nop
    bal     .Lpif_wr64b
    nop
    bal     .Lsi_wait_idle
    nop
    ori     $t0, $zero, 0xAA01
    sh      $t0, 62($s1)            /* CPU SH 0xAA01 -> 0xBFC0_07FE */
    bal     .Lsi_wait_idle
    nop
    lw      $t1, 60($s1)            /* 4709.4: CPU LW w15 */
    save32  $t1
    bal     .Lpif_rd64b
    nop
    lw      $t1, 60($s3)            /* 4709.5: RD64B w15 */
    save32  $t1

    /* 4709.6: Seed WR64B(ch1, ctrl=0, fill=0x33) -> CPU SB 0x55 to 0x7FC (byte 60) -> CPU LW w15 */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x33
    ori     $a2, $zero, 0x00
    bal     .Lpif_prep_ch1
    nop
    bal     .Lpif_wr64b
    nop
    bal     .Lsi_wait_idle
    nop
    ori     $t0, $zero, 0x55
    sb      $t0, 60($s1)            /* CPU SB 0x55 -> 0xBFC0_07FC */
    bal     .Lsi_wait_idle
    nop
    lw      $t1, 60($s1)            /* 4709.6: CPU LW w15 */
    save32  $t1

    /* 4709.7: Seed WR64B(ch1, ctrl=0, fill=0x33) -> CPU SB 0x20 to 0x7FF -> RD64B w15 */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x33
    ori     $a2, $zero, 0x00
    bal     .Lpif_prep_ch1
    nop
    bal     .Lpif_wr64b
    nop
    bal     .Lsi_wait_idle
    nop
    ori     $t0, $zero, 0x20
    sb      $t0, 63($s1)            /* CPU SB 0x20 -> 0xBFC0_07FF */
    bal     .Lsi_wait_idle
    nop
    bal     .Lpif_rd64b
    nop
    lw      $t1, 60($s3)            /* 4709.7: RD64B w15 */
    save32  $t1

    /* =====================================================================
     * 4710 (8 words): Direct CPU SW to PIF RAM & pure CPU-constructed Joybus
     *                 frame (w3_p47, w3_p52, w3_p53) on ch1
     * ===================================================================== */
    /* 4710.0 & 4710.1: Back-to-back CPU SW to PIF RAM (no IO_BUSY wait between SWs!)
     *   w0 starts with 0xFE (Joybus END marker) so RD64B never dispatches ch0! */
    bal     .Lpif_clear_zero
    nop
    bal     .Lsi_wait_idle
    nop
    load32  $t0, 0xFE203000
    load32  $t3, 0x11203001
    sw      $t0, 0($s1)
    sw      $t3, 4($s1)             /* immediate 2nd SW without waiting IO_BUSY */
    sw      $zero, 60($s1)
    bal     .Lsi_wait_idle
    nop
    lw      $t1, 4($s1)             /* 4710.0: CPU LW w1 after back-to-back SW */
    save32  $t1
    bal     .Lpif_rd64b
    nop
    lw      $t1, 4($s3)             /* 4710.1: RD64B w1 after back-to-back SW */
    save32  $t1

    /* 4710.2..5: Pure CPU-constructed ch1 Joybus via SW (w0, w1, w15=0x01) -> CPU LW & RD64B */
    bal     .Lpif_clear_zero
    nop
    bal     .Lsi_wait_idle
    nop
    load32  $t0, 0x00010300
    sw      $t0, 0($s1)
    bal     .Lsi_wait_idle
    nop
    load32  $t0, 0xAABBCCFE
    sw      $t0, 4($s1)
    bal     .Lsi_wait_idle
    nop
    ori     $t0, $zero, 0x01
    sw      $t0, 60($s1)            /* CPU SW 0x00000001 -> 0xBFC0_07FC */
    bal     .Lsi_wait_idle
    nop
    lw      $t1, 0($s1)             /* 4710.2: CPU LW w0 before RD64B */
    bal     .Lsi_wait_idle
    nop
    lw      $t2, 60($s1)            /* 4710.3: CPU LW w15 before RD64B */
    save32  $t1
    save32  $t2
    bal     .Lpif_rd64b
    nop
    lw      $t1, 0($s3)             /* 4710.4: RD64B w0 */
    lw      $t2, 60($s3)            /* 4710.5: RD64B w15 */
    save32  $t1
    save32  $t2

    /* 4710.6 & 4710.7: Seed WR64B(ch1, ctrl=0, fill=0x33) -> CPU SW 0x11223320 -> 0x7FC -> CPU LW & RD64B */
    bal     .Lpif_clear_zero
    nop
    ori     $a1, $zero, 0x33
    ori     $a2, $zero, 0x00
    bal     .Lpif_prep_ch1
    nop
    bal     .Lpif_wr64b
    nop
    bal     .Lsi_wait_idle
    nop
    load32  $t0, 0x11223320
    sw      $t0, 60($s1)
    bal     .Lsi_wait_idle
    nop
    lw      $t1, 60($s1)            /* 4710.6: CPU LW w15 */
    save32  $t1
    bal     .Lpif_rd64b
    nop
    lw      $t1, 60($s3)            /* 4710.7: RD64B w15 */
    save32  $t1

    /* =====================================================================
     * 4711 (8 words): Unaligned SI_DRAM_ADDR (+1/+4/+5) on WR64B & RD64B
     *                 (w3_p59, w3_p60) — ctrl byte GUARANTEED 0x00!
     * ===================================================================== */
    /* Prepare 96-byte unaligned WR64B source at 0xA026_0000:
     *   bytes 0..59 = (bi * 7 + 0x11) & 0xFF
     *   bytes 60..95 = 0x00 (guarantees PIF byte 63 == 0x00 for ANY alignment +0..+7!) */
    or      $t0, $s2, $zero
    ori     $t1, $zero, 0
    ori     $t2, $zero, 60
    ori     $t3, $zero, 0x11
.L4711_src_fill:
    sb      $t3, 0($t0)
    addiu   $t3, $t3, 7
    addiu   $t0, $t0, 1
    addiu   $t1, $t1, 1
    bne     $t1, $t2, .L4711_src_fill
    nop
    ori     $t2, $zero, 96
.L4711_src_zero:
    sb      $zero, 0($t0)
    addiu   $t0, $t0, 1
    addiu   $t1, $t1, 1
    bne     $t1, $t2, .L4711_src_zero
    nop

    /* 4711.0: WR64B with SI_DRAM_ADDR = 0x0026_000C (+4) -> post SI_DRAM_ADDR */
    load32  $t0, 0x0026000C
    sw      $t0, 0x00($s0)
    load32  $t1, 0x1FC007C0
    sw      $t1, 0x10($s0)          /* WR64B */
    bal     .Lsi_wait_idle
    nop
    lw      $t2, 0x00($s0)          /* 4711.0: post SI_DRAM_ADDR (+4) */
    sw      $zero, 0x18($s0)
    save32  $t2

    /* 4711.1 & 4711.2: WR64B with SI_DRAM_ADDR = 0x0026_000D (+5) -> [post SI_DRAM_ADDR, RD64B w0] */
    load32  $t0, 0x0026000D
    sw      $t0, 0x00($s0)
    load32  $t1, 0x1FC007C0
    sw      $t1, 0x10($s0)          /* WR64B */
    bal     .Lsi_wait_idle
    nop
    lw      $t2, 0x00($s0)          /* 4711.1: post SI_DRAM_ADDR (+5) */
    sw      $zero, 0x18($s0)
    save32  $t2
    bal     .Lpif_rd64b
    nop
    lw      $t3, 0($s3)             /* 4711.2: RD64B w0 (bytes written by WR64B +5) */
    save32  $t3

    /* Seed recognizable 64B pattern (w0=0xFEB2C300 so byte 0 is 0xFE END marker,
     * w1..w14=0xA1B2C301..0E, w15=0) into PIF RAM via aligned WR64B */
    or      $t0, $s2, $zero
    load32  $t1, 0xFEB2C300
    sw      $t1, 0($t0)
    addiu   $t0, $t0, 4
    load32  $t1, 0xA1B2C301
    ori     $t2, $zero, 14
.L4711_pif_seed:
    sw      $t1, 0($t0)
    addiu   $t1, $t1, 1
    addiu   $t0, $t0, 4
    addiu   $t2, $t2, -1
    bne     $t2, $zero, .L4711_pif_seed
    nop
    sw      $zero, 0($t0)           /* w15 = 0x00000000 (ctrl=0) */
    bal     .Lpif_wr64b
    nop

    /* 4711.3..5: RD64B with SI_DRAM_ADDR = 0x0026_0209 (+1) into 0x5A5A5A5A canary buffer */
    load32  $s4, 0xA0260200
    bal     .L4711_fill_canary
    nop
    load32  $t0, 0x00260209
    sw      $t0, 0x00($s0)
    load32  $t1, 0x1FC007C0
    sw      $t1, 0x04($s0)          /* RD64B */
    bal     .Lsi_wait_idle
    nop
    lw      $t2, 0x00($s0)          /* 4711.3: post SI_DRAM_ADDR (+1) */
    sw      $zero, 0x18($s0)
    lw      $t3, 0x08($s4)          /* 4711.4: RDRAM[0x208] */
    lw      $t4, 0x48($s4)          /* 4711.5: RDRAM[0x248] (tail guard) */
    save32  $t2
    save32  $t3
    save32  $t4

    /* 4711.6 & 4711.7: RD64B with SI_DRAM_ADDR = 0x0026_020D (+5) into 0x5A5A5A5A canary buffer */
    bal     .L4711_fill_canary
    nop
    load32  $t0, 0x0026020D
    sw      $t0, 0x00($s0)
    load32  $t1, 0x1FC007C0
    sw      $t1, 0x04($s0)          /* RD64B */
    bal     .Lsi_wait_idle
    nop
    sw      $zero, 0x18($s0)
    lw      $t3, 0x08($s4)          /* 4711.6: RDRAM[0x208] (+0 slot) */
    lw      $t4, 0x0C($s4)          /* 4711.7: RDRAM[0x20C] (+4 slot) */
    save32  $t3
    save32  $t4

    /* =====================================================================
     * Clean warm-reset-safe teardown & state restoration
     * ===================================================================== */
    bal     .Lpif_clear_zero
    nop
    clear_fcsr
    /* Clear MI mask & PI/SI/SP status */
    lui     $t0, 0xA430
    ori     $t1, $zero, 0x1280
    sw      $t1, 0x00($t0)
    ori     $t1, $zero, 0x0555
    sw      $t1, 0x0C($t0)
    sw      $zero, 0x18($s0)        /* SI_STATUS clear */
    lui     $t0, 0xA460
    ori     $t1, $zero, 0x0003
    sw      $t1, 0x10($t0)          /* PI_STATUS clear */

    /* Restore Config ($16), Status ($12), and original 3 exception vectors */
    lw      $t0, 40($sp)
    mtc0    $t0, $16
    lw      $t0, 36($sp)
    mtc0    $t0, $12
    nop
    nop
    nop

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

    /* Clear ExcDiag scratch */
    or      $t0, $s7, $zero
    ori     $t1, $zero, 20
.Ltb4_clr_diag:
    sw      $zero, 0($t0)
    addiu   $t0, $t0, 4
    addiu   $t1, $t1, -1
    bne     $t1, $zero, .Ltb4_clr_diag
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
 * Local bounded SI/PIF helpers (preserve $a0, $s0..$s4, $s7; leaf except where noted)
 * ========================================================================= */
.Lsi_wait_idle:
    lui     $t8, 0x0004             /* bounded 262144 spins */
.Lsi_wi_lp:
    lw      $t9, 0x18($s0)          /* SI_STATUS */
    andi    $t9, $t9, 0x0003        /* DMA_BUSY | IO_BUSY */
    beq     $t9, $zero, .Lsi_wi_ok
    addiu   $t8, $t8, -1
    bne     $t8, $zero, .Lsi_wi_lp
    nop
.Lsi_wi_ok:
    jr      $ra
    nop

/* Fill 64B TX buffer ($s2) with byte $a1 replicated 4x, byte 63 = $a2 */
.Lpif_fill_tx:
    andi    $t8, $a1, 0xFF
    sll     $t9, $t8, 8
    or      $t8, $t8, $t9
    sll     $t9, $t8, 16
    or      $t8, $t8, $t9           /* fill word */
    or      $t9, $s2, $zero
    ori     $t7, $zero, 16
.Lpif_ftx_lp:
    sw      $t8, 0($t9)
    addiu   $t9, $t9, 4
    addiu   $t7, $t7, -1
    bne     $t7, $zero, .Lpif_ftx_lp
    nop
    sb      $a2, 63($s2)
    jr      $ra
    nop

/* Prepare ch1 INFO [00 01 03 00 AA BB CC FE] in $s2 with fill=$a1, ctrl=$a2 */
.Lpif_prep_ch1:
    or      $s5, $ra, $zero
    bal     .Lpif_fill_tx
    nop
    load32  $t8, 0x00010300
    load32  $t9, 0xAABBCCFE
    sw      $t8, 0($s2)
    sw      $t9, 4($s2)
    jr      $s5
    nop

/* Execute WR64B from 0x0026_0000 ($s2) to PIF RAM */
.Lpif_wr64b:
    or      $s6, $ra, $zero
    load32  $t8, 0x00260000
    sw      $t8, 0x00($s0)          /* SI_DRAM_ADDR */
    load32  $t8, 0x1FC007C0
    sw      $t8, 0x10($s0)          /* SI_PIF_AD_WR64B */
    bal     .Lsi_wait_idle
    nop
    sw      $zero, 0x18($s0)        /* clear SI_STATUS */
    jr      $s6
    nop

/* Execute RD64B from PIF RAM to 0x0026_0100 ($s3), pre-seeding $s3 with 0x5A5A5A5A */
.Lpif_rd64b:
    or      $s6, $ra, $zero
    load32  $t8, 0x5A5A5A5A
    or      $t9, $s3, $zero
    ori     $t7, $zero, 16
.Lpif_rd_pre:
    sw      $t8, 0($t9)
    addiu   $t9, $t9, 4
    addiu   $t7, $t7, -1
    bne     $t7, $zero, .Lpif_rd_pre
    nop
    load32  $t8, 0x00260100
    sw      $t8, 0x00($s0)          /* SI_DRAM_ADDR */
    load32  $t8, 0x1FC007C0
    sw      $t8, 0x04($s0)          /* SI_PIF_AD_RD64B */
    bal     .Lsi_wait_idle
    nop
    sw      $zero, 0x18($s0)        /* clear SI_STATUS */
    jr      $s6
    nop

/* WR64B + RD64B pair */
.Lpif_wr_rd:
    or      $s5, $ra, $zero
    bal     .Lpif_wr64b
    nop
    bal     .Lpif_rd64b
    nop
    jr      $s5
    nop

/* Prep ch1 INFO (fill=$a1, ctrl=$a2) + WR64B + RD64B */
.Lpif_xchg_ch1:
    or      $v1, $ra, $zero
    bal     .Lpif_prep_ch1
    nop
    bal     .Lpif_wr_rd
    nop
    jr      $v1
    nop

/* Zero all 64 bytes of PIF RAM via WR64B (ctrl=0x00) */
.Lpif_clear_zero:
    or      $v1, $ra, $zero
    ori     $a1, $zero, 0x00
    ori     $a2, $zero, 0x00
    bal     .Lpif_fill_tx
    nop
    bal     .Lpif_wr64b
    nop
    jr      $v1
    nop

/* Fill 80 bytes at $s4 (0xA026_0200) with 0x5A5A5A5A canary */
.L4711_fill_canary:
    load32  $t8, 0x5A5A5A5A
    or      $t9, $s4, $zero
    ori     $t7, $zero, 20
.L4711_fc_lp:
    sw      $t8, 0($t9)
    addiu   $t9, $t9, 4
    addiu   $t7, $t7, -1
    bne     $t7, $zero, .L4711_fc_lp
    nop
    jr      $ra
    nop

/* =========================================================================
 * Local 3-vector exception trampoline & handler (uses ONLY $k0, $k1, ExcDiag)
 * ========================================================================= */
    .balign 4
.Ltb4_trampoline:
    j       .Ltb4_handler
    ori     $k0, $zero, 2           /* 0x8000_0000: TLB Refill */
    ori     $k0, $zero, 3           /* 0x8000_0080: XTLB Refill */
    ori     $k0, $zero, 1           /* 0x8000_0180: General Exception */

.Ltb4_handler:
    lui     $k1, 0xA03F
    ori     $k1, $k1, 0xE800
    sw      $k0, 0x24($k1)          /* scratch_vec */
    lw      $k0, 0x00($k1)          /* exc_count */
    bne     $k0, $zero, .Ltb4_inc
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

.Ltb4_inc:
    lw      $k0, 0x00($k1)
    addiu   $k0, $k0, 1
    sw      $k0, 0x00($k1)

    lw      $k0, 0x08($k1)          /* recovery_pc (sign-extended KSEG0) */
    bne     $k0, $zero, .Ltb4_eret
    nop
    dmfc0   $k0, $14
    daddiu  $k0, $k0, 4
.Ltb4_eret:
    dmtc0   $k0, $14
    nop
    nop
    nop
    eret
    nop
probe_tiebreak4_end:
