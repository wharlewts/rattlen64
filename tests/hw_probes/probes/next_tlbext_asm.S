/* Handwritten MIPS III COP0/TLB & Trap extended functional probe (`next_tlbext`).
 * NEC VR4300 User's Manual (U10504EJ7V0UMJ1) Ch. 5, 6, 16.
 *
 * Temporarily installs a local vector trampoline at 0x8000_0000 (refill, vec=2)
 * and 0x8000_0180 (general, vec=1), captures full COP0 state into uncached
 * KSEG1 0xA03F_E800, and restores all 32 TLB slots + vectors before returning.
 * Zero timing assumptions. Never writes COP0 Index >= 32.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_tlbext
    .globl probe_tlbext_end

    .macro save32 reg
    sw      \reg, 0($a0)
    addiu   $a0, $a0, 4
    .endm

    .macro publish_vec base, off
    cache   0x19, \off(\base)
    sync
    cache   0x10, \off(\base)
    nop
    nop
    nop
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

    .macro diag_arm rec_lbl
    sw      $zero, 0x00($s7)        /* exc_count */
    ori     $t8, $zero, 4
    sw      $t8, 0x04($s7)          /* max_exc */
    la      $t8, \rec_lbl
    sw      $t8, 0x08($s7)          /* recovery_pc */
    sw      $zero, 0x0C($s7)        /* first_vec */
    sw      $zero, 0x10($s7)        /* first_cause */
    sw      $zero, 0x14($s7)        /* first_epc */
    sw      $zero, 0x18($s7)        /* first_badvaddr */
    sw      $zero, 0x1C($s7)        /* first_context */
    sw      $zero, 0x20($s7)        /* first_xcontext_lo */
    sw      $zero, 0x24($s7)        /* first_entryhi */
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

    /* Record taken trap: word0 = (exc<<16)|(epc_ok<<8)|(vec<<4), word1 = cause & 0x8000007C */
    .macro trap_taken_rec epc_lbl
    sw      $zero, 0x08($s7)
    lw      $t0, 0x00($s7)          /* exc_count */
    lw      $t1, 0x0C($s7)          /* first_vec */
    lw      $t2, 0x10($s7)          /* first_cause */
    lw      $t3, 0x14($s7)          /* first_epc */
    la      $t4, \epc_lbl
    xor     $t3, $t3, $t4
    sltiu   $t3, $t3, 1             /* epc_ok */
    sll     $t0, $t0, 16
    sll     $t3, $t3, 8
    sll     $t1, $t1, 4
    or      $t0, $t0, $t3
    or      $t0, $t0, $t1
    save32  $t0
    lui     $t4, 0x8000
    ori     $t4, $t4, 0x007C
    and     $t2, $t2, $t4
    save32  $t2
    .endm

    /* Record single-word trap summary: (exc_count<<16) | (cause&0x7C if exc else reached) */
    .macro trap_1w_rec
    sw      $zero, 0x08($s7)
    lw      $t0, 0x00($s7)
    lw      $t1, 0x10($s7)
    bne     $t0, $zero, 1f
    andi    $t1, $t1, 0x007C
    ori     $t1, $zero, 1           /* reached without trapping */
1:  sll     $t0, $t0, 16
    or      $t0, $t0, $t1
    save32  $t0
    .endm

probe_tlbext:
    addiu   $sp, $sp, -64
    sw      $s0, 0($sp)
    sw      $s1, 4($sp)
    sw      $s2, 8($sp)
    sw      $s3, 12($sp)
    sw      $s4, 16($sp)
    sw      $s5, 20($sp)
    sw      $s6, 24($sp)
    sw      $s7, 28($sp)
    sw      $ra, 32($sp)

    /* Save original Status and both patched vector pairs on stack */
    mfc0    $t0, $12
    nop
    sw      $t0, 36($sp)

    lui     $t2, 0x8000
    lw      $t4, 0x0000($t2)
    lw      $t5, 0x0004($t2)
    lw      $t6, 0x0180($t2)
    lw      $t7, 0x0184($t2)
    sw      $t4, 40($sp)
    sw      $t5, 44($sp)
    sw      $t6, 48($sp)
    sw      $t7, 52($sp)

    /* Patch 0x8000_0000 (refill: vec=2) and 0x8000_0180 (general: vec=1) */
    la      $t3, .Ltlb_trampoline
    lw      $t8, 0($t3)             /* j .Ltlb_handler */
    lw      $t9, 4($t3)             /* ori $k0, $zero, 2 */
    sw      $t8, 0x0000($t2)
    sw      $t9, 0x0004($t2)
    lw      $t9, 8($t3)             /* ori $k0, $zero, 1 */
    sw      $t8, 0x0180($t2)
    sw      $t9, 0x0184($t2)
    publish_vec $t2, 0x0000
    publish_vec $t2, 0x0180

    lui     $s7, 0xA03F
    ori     $s7, $s7, 0xE800        /* uncached diag buffer */

    /* Clear Context & XContext PTEBase */
    mtc0    $zero, $4
    dmtc0   $zero, $20
    nop
    nop

    /* 3299 (1): Preflight magic "TLB2" */
    load32  $t0, 0x544C4232
    save32  $t0

    /* =====================================================================
     * 3200 (14): PageMask variable page sizes (4K, 16K, 64K, 256K, 1M, 4M, 16M)
     * Test both even (EntryLo0) and odd (EntryLo1) pages for every size.
     * ===================================================================== */
    /* 1. 4 KiB: PA 0x00240000 (even) / 0x00241004 (odd) */
    load32  $t0, 0xA0240000
    load32  $t1, 0x4B000001
    sw      $t1, 0($t0)
    load32  $t0, 0xA0241004
    load32  $t1, 0x4B000002
    sw      $t1, 0($t0)
    tlb_write 0, 0x00000000, 0x10000000, 0x00009017, 0x00009057
    load32  $t0, 0x10000000
    lw      $t1, 0($t0)
    save32  $t1
    load32  $t0, 0x10001004
    lw      $t1, 0($t0)
    save32  $t1

    /* 2. 16 KiB: PA 0x00240000 / 0x00244004 */
    load32  $t0, 0xA0240000
    load32  $t1, 0x16B00001
    sw      $t1, 0($t0)
    load32  $t0, 0xA0244004
    load32  $t1, 0x16B00002
    sw      $t1, 0($t0)
    tlb_write 0, 0x00006000, 0x10000000, 0x00009017, 0x00009117
    load32  $t0, 0x10000000
    lw      $t1, 0($t0)
    save32  $t1
    load32  $t0, 0x10004004
    lw      $t1, 0($t0)
    save32  $t1

    /* 3. 64 KiB: PA 0x00240000 / 0x00250004 */
    load32  $t0, 0xA0240000
    load32  $t1, 0x64B00001
    sw      $t1, 0($t0)
    load32  $t0, 0xA0250004
    load32  $t1, 0x64B00002
    sw      $t1, 0($t0)
    tlb_write 0, 0x0001E000, 0x10000000, 0x00009017, 0x00009417
    load32  $t0, 0x10000000
    lw      $t1, 0($t0)
    save32  $t1
    load32  $t0, 0x10010004
    lw      $t1, 0($t0)
    save32  $t1

    /* 4. 256 KiB: PA 0x00240000 / 0x00280004 */
    load32  $t0, 0xA0240000
    load32  $t1, 0x25600001
    sw      $t1, 0($t0)
    load32  $t0, 0xA0280004
    load32  $t1, 0x25600002
    sw      $t1, 0($t0)
    tlb_write 0, 0x0007E000, 0x10000000, 0x00009017, 0x0000A017
    load32  $t0, 0x10000000
    lw      $t1, 0($t0)
    save32  $t1
    load32  $t0, 0x10040004
    lw      $t1, 0($t0)
    save32  $t1

    /* 5. 1 MiB: PA 0x00200000+0x40000 / 0x00300000+0x40004 */
    load32  $t0, 0xA0240000
    load32  $t1, 0x10000001
    sw      $t1, 0($t0)
    load32  $t0, 0xA0340004
    load32  $t1, 0x10000002
    sw      $t1, 0($t0)
    tlb_write 0, 0x001FE000, 0x10000000, 0x00008017, 0x0000C017
    load32  $t0, 0x10040000
    lw      $t1, 0($t0)
    save32  $t1
    load32  $t0, 0x10140004
    lw      $t1, 0($t0)
    save32  $t1

    /* 6. 4 MiB: PA 0x00000000+0x240000 / 0x00000000+0x240004 */
    load32  $t0, 0xA0240000
    load32  $t1, 0x40000001
    sw      $t1, 0($t0)
    load32  $t1, 0x40000002
    sw      $t1, 4($t0)
    tlb_write 0, 0x007FE000, 0x10000000, 0x00000017, 0x00000017
    load32  $t0, 0x10240000
    lw      $t1, 0($t0)
    save32  $t1
    load32  $t0, 0x10640004
    lw      $t1, 0($t0)
    save32  $t1

    /* 7. 16 MiB: PA 0x00000000+0x240000 / 0x00000000+0x240004 */
    load32  $t0, 0xA0240000
    load32  $t1, 0x16000001
    sw      $t1, 0($t0)
    load32  $t1, 0x16000002
    sw      $t1, 4($t0)
    tlb_write 0, 0x01FFE000, 0x10000000, 0x00000017, 0x00000017
    load32  $t0, 0x10240000
    lw      $t1, 0($t0)
    save32  $t1
    load32  $t0, 0x11240004
    lw      $t1, 0($t0)
    save32  $t1

    /* Clear slot 0 (16 MiB mapping from 3200) before 3201! */
    tlb_write 0, 0, 0x80000000, 0, 0

    /* =====================================================================
     * 3201 (10): Global G bit (G = G0 & G1) and ASID matching / mismatch
     * ===================================================================== */
    load32  $t0, 0xA0240000
    load32  $t1, 0xA1100001
    sw      $t1, 0($t0)

    /* 1. G0=1, G1=1, entry ASID=0x11; current ASID=0x22 -> hit! */
    tlb_write 1, 0x00000000, 0x10010011, 0x00009017, 0x00009057
    load32  $t8, 0x10010022
    mtc0    $t8, $10
    nop
    nop
    nop
    tlbp
    nop
    nop
    mfc0    $t2, $0                 /* should be 1 */
    load32  $t0, 0x10010000
    lw      $t1, 0($t0)             /* 0xA1100001 */
    save32  $t1
    save32  $t2

    /* 2. G0=0, G1=0, entry ASID=0x11; current ASID=0x11 -> hit! */
    tlb_write 1, 0x00000000, 0x10010011, 0x00009016, 0x00009056
    load32  $t8, 0x10010011
    mtc0    $t8, $10
    nop
    nop
    nop
    tlbp
    nop
    nop
    mfc0    $t2, $0                 /* 1 */
    load32  $t0, 0x10010000
    lw      $t1, 0($t0)             /* 0xA1100001 */
    save32  $t1
    save32  $t2

    /* 3. Same non-global entry (ASID=0x11); current ASID=0x22 -> TLBL Refill! */
    load32  $t8, 0x10010022
    mtc0    $t8, $10
    nop
    nop
    nop
    tlbp
    nop
    nop
    mfc0    $t2, $0                 /* bit 31 set (miss) */
    diag_arm .L3201_rec
    load32  $t0, 0x10010000
    lw      $t1, 0($t0)
.L3201_rec:
    sw      $zero, 0x08($s7)
    lw      $t3, 0x00($s7)          /* exc_count = 1 */
    lw      $t4, 0x0C($s7)          /* vec = 2 (refill) */
    lw      $t5, 0x10($s7)          /* cause (ExcCode=2 -> 0x08) */
    sll     $t3, $t3, 24
    sll     $t4, $t4, 16
    andi    $t5, $t5, 0x7C
    or      $t3, $t3, $t4
    or      $t3, $t3, $t5
    save32  $t3                     /* 0x01020008 */
    lui     $t6, 0x8000
    and     $t2, $t2, $t6
    save32  $t2                     /* 0x80000000 */

    /* 4. Asymmetric G0=1, G1=0 -> stored G = G0 & G1 = 0! */
    tlb_write 1, 0x00000000, 0x10010011, 0x00009017, 0x00009056
    load32  $t8, 0x10010022
    mtc0    $t8, $10
    nop
    nop
    nop
    tlbp
    nop
    nop
    mfc0    $t2, $0
    ori     $t8, $zero, 1
    mtc0    $t8, $0
    nop
    nop
    tlbr
    nop
    nop
    mfc0    $t3, $2
    mfc0    $t4, $3
    andi    $t3, $t3, 1
    andi    $t4, $t4, 1
    sll     $t4, $t4, 1
    or      $t3, $t3, $t4
    lui     $t6, 0x8000
    and     $t2, $t2, $t6
    save32  $t2                     /* 0x80000000 (miss) */
    save32  $t3                     /* 0 (both G bits cleared!) */

    /* 5. Reverse asymmetric G0=0, G1=1 -> stored G = 0! */
    tlb_write 1, 0x00000000, 0x10010011, 0x00009016, 0x00009057
    load32  $t8, 0x10010022
    mtc0    $t8, $10
    nop
    nop
    nop
    tlbp
    nop
    nop
    mfc0    $t2, $0
    ori     $t8, $zero, 1
    mtc0    $t8, $0
    nop
    nop
    tlbr
    nop
    nop
    mfc0    $t3, $2
    mfc0    $t4, $3
    andi    $t3, $t3, 1
    andi    $t4, $t4, 1
    sll     $t4, $t4, 1
    or      $t3, $t3, $t4
    lui     $t6, 0x8000
    and     $t2, $t2, $t6
    save32  $t2                     /* 0x80000000 */
    save32  $t3                     /* 0 */

    /* Clear slots 0 and 1 before 3202 */
    tlb_write 0, 0, 0x80000000, 0, 0
    tlb_write 1, 0, 0x80000000, 0, 0

    /* =====================================================================
     * 3202 (12): Dirty D=0 store -> TLB Modified (ExcCode=1) ordinary + BD,
     * checking BadVAddr, Context, XContext, EntryHi, mem untouched, then D=1
     * ===================================================================== */
    load32  $t0, 0xA0242008
    load32  $t1, 0x55AA1234
    sw      $t1, 0($t0)
    /* Map VA 0x10020000 -> PA 0x00242000 (PFN=0x242 -> 0x9080), C=2, D=0, V=1, G=1 -> 0x9093 */
    tlb_write 2, 0x00000000, 0x10020033, 0x00009093, 0x000090D3
    /* Set current ASID = 0x33, VPN2 = 0x00000000 to verify EntryHi updates VPN2 & keeps ASID! */
    ori     $t8, $zero, 0x33
    mtc0    $t8, $10
    mtc0    $zero, $4
    dmtc0   $zero, $20
    nop
    nop
    load32  $t0, 0x10020008
    load32  $t9, 0xDEADBEEF
    diag_arm .L3202_rec1
.L3202_epc1:
    sw      $t9, 0($t0)
.L3202_rec1:
    sw      $zero, 0x08($s7)
    lw      $t1, 0x00($s7)          /* exc_count = 1 */
    lw      $t2, 0x0C($s7)          /* vec = 1 (general) */
    lw      $t3, 0x10($s7)          /* cause */
    lui     $t8, 0x8000
    ori     $t8, $t8, 0x007C
    and     $t3, $t3, $t8           /* 0x00000004 (ExcCode=1) */
    lw      $t4, 0x14($s7)          /* epc */
    la      $t8, .L3202_epc1
    xor     $t4, $t4, $t8
    sltiu   $t4, $t4, 1             /* epc_ok = 1 */
    lw      $t5, 0x18($s7)          /* BadVAddr = 0x10020008 */
    lw      $t6, 0x1C($s7)          /* Context */
    load32  $t8, 0x007FFFF0
    and     $t6, $t6, $t8           /* 0x00080100 */
    lw      $t7, 0x20($s7)          /* XContext_lo */
    load32  $t8, 0xFFFFFFF0
    and     $t7, $t7, $t8           /* 0x00080100 */
    lw      $s0, 0x24($s7)          /* EntryHi = 0x10020033 */
    load32  $s1, 0xA0242008
    lw      $s1, 0($s1)             /* mem untouched = 0x55AA1234 */
    save32  $t1
    save32  $t2
    save32  $t3
    save32  $t4
    save32  $t5
    save32  $t6
    save32  $t7
    save32  $s0
    save32  $s1

    /* D=0 store in branch delay slot! */
    load32  $t0, 0x10020008
    load32  $t9, 0xDEADBEEF
    diag_arm .L3202_rec2
.L3202_epc2:
    beq     $zero, $zero, .L3202_rec2
    sw      $t9, 0($t0)
.L3202_rec2:
    trap_taken_rec .L3202_epc2      /* 2 words: 0x00010110, 0x80000004 */

    /* Now set D=1 (0x9097) -> store succeeds! */
    tlb_write 2, 0x00000000, 0x10020033, 0x00009097, 0x000090D7
    load32  $t0, 0x10020008
    load32  $t9, 0xDEADBEEF
    sw      $t9, 0($t0)
    load32  $s1, 0xA0242008
    lw      $s1, 0($s1)
    save32  $s1                     /* 0xDEADBEEF */

    /* =====================================================================
     * 3203 (10): TLB Invalid on Store (ExcCode=3, general) vs
     * TLB Refill on Store (ExcCode=3, refill vector 0x80000000)
     * ===================================================================== */
    tlb_write 3, 0x00000000, 0x10030044, 0x000090D5, 0x000090D5  /* V=0, D=1, G=1 */
    ori     $t8, $zero, 0x44
    mtc0    $t8, $10
    nop
    nop
    load32  $t0, 0x10030004
    load32  $t9, 0x11223344
    diag_arm .L3203_rec1
    sw      $t9, 0($t0)
.L3203_rec1:
    sw      $zero, 0x08($s7)
    lw      $t1, 0x00($s7)          /* exc_count = 1 */
    lw      $t2, 0x0C($s7)          /* vec = 1 (general) */
    lw      $t3, 0x10($s7)
    andi    $t3, $t3, 0x7C          /* 0x0C (ExcCode=3 TLBS) */
    lw      $t4, 0x18($s7)          /* BadVAddr = 0x10030004 */
    lw      $t5, 0x24($s7)          /* EntryHi = 0x10030044 */
    save32  $t1
    save32  $t2
    save32  $t3
    save32  $t4
    save32  $t5

    /* Unmapped VA 0x10040004 -> TLB Refill on Store (vec=2, ExcCode=3) */
    ori     $t8, $zero, 0x44
    mtc0    $t8, $10
    nop
    nop
    load32  $t0, 0x10040004
    diag_arm .L3203_rec2
    sw      $t9, 0($t0)
.L3203_rec2:
    sw      $zero, 0x08($s7)
    lw      $t1, 0x00($s7)          /* 1 */
    lw      $t2, 0x0C($s7)          /* 2 (refill!) */
    lw      $t3, 0x10($s7)
    andi    $t3, $t3, 0x7C          /* 0x0C */
    lw      $t4, 0x18($s7)          /* 0x10040004 */
    lw      $t5, 0x24($s7)          /* 0x10040044 */
    save32  $t1
    save32  $t2
    save32  $t3
    save32  $t4
    save32  $t5

    /* =====================================================================
     * 3204 (12): TLBP hit/mask/miss and TLBR readback masking of
     * PageMask, EntryHi, EntryLo0, EntryLo1
     * ===================================================================== */
    tlb_write 5, 0x0001E000, 0x1235E0AA, 0x3FFFFFFF, 0x3FFFFFFE
    /* Clobber CP0 regs */
    mtc0    $zero, $5
    mtc0    $zero, $2
    mtc0    $zero, $3

    /* TLBP exact match */
    load32  $t8, 0x123400AA
    mtc0    $t8, $10
    nop
    nop
    tlbp
    nop
    nop
    mfc0    $t0, $0                 /* 5 */
    save32  $t0

    /* TLBP with non-zero bits inside 64 KiB mask (0x123480AA) -> still hits 5! */
    load32  $t8, 0x123480AA
    mtc0    $t8, $10
    nop
    nop
    tlbp
    nop
    nop
    mfc0    $t0, $0                 /* 5 */
    save32  $t0

    /* TLBP with wrong ASID (0xBB) -> miss (0x80000000) */
    load32  $t8, 0x123400BB
    mtc0    $t8, $10
    nop
    nop
    tlbp
    nop
    nop
    mfc0    $t0, $0                 /* 0x80000000 */
    save32  $t0

    /* TLBR from slot 5 */
    ori     $t8, $zero, 5
    mtc0    $t8, $0
    nop
    nop
    tlbr
    nop
    nop
    mfc0    $t0, $5                 /* PageMask = 0x0001E000 */
    mfc0    $t1, $10                /* EntryHi = 0x123400AA (VPN2 masked by PM!) */
    mfc0    $t2, $2                 /* EntryLo0 = 0x03FFFFFE (26-bit mask, G=0) */
    mfc0    $t3, $3                 /* EntryLo1 = 0x03FFFFFE */
    save32  $t0
    save32  $t1
    save32  $t2
    save32  $t3

    /* Slot 5 with G=1 on both Lo0 & Lo1, PM=0 */
    tlb_write 5, 0x00000000, 0x123400AA, 0x00009017, 0x00009057
    load32  $t8, 0x123400FF         /* different ASID, global matches! */
    mtc0    $t8, $10
    nop
    nop
    tlbp
    nop
    nop
    mfc0    $t0, $0                 /* 5 */
    save32  $t0
    ori     $t8, $zero, 5
    mtc0    $t8, $0
    nop
    nop
    tlbr
    nop
    nop
    mfc0    $t0, $5                 /* 0 */
    mfc0    $t1, $10                /* 0x123400AA */
    mfc0    $t2, $2                 /* 0x00009017 */
    mfc0    $t3, $3                 /* 0x00009057 */
    save32  $t0
    save32  $t1
    save32  $t2
    save32  $t3

    /* =====================================================================
     * 3205 (12): Register traps TAKEN (TEQ, TNE, TLT, TLTU(BD), TGE, TGEU(BD))
     * ExcCode = 13 (0x34), vec = 1
     * ===================================================================== */
    ori     $s0, $zero, 5
    ori     $s1, $zero, 5
    diag_arm .L3205_1_rec
.L3205_1_epc:
    teq     $s0, $s1
.L3205_1_rec:
    trap_taken_rec .L3205_1_epc

    ori     $s1, $zero, 6
    diag_arm .L3205_2_rec
.L3205_2_epc:
    tne     $s0, $s1
.L3205_2_rec:
    trap_taken_rec .L3205_2_epc

    addiu   $s0, $zero, -1
    or      $s1, $zero, $zero
    diag_arm .L3205_3_rec
.L3205_3_epc:
    tlt     $s0, $s1                /* -1 < 0 signed -> trap */
.L3205_3_rec:
    trap_taken_rec .L3205_3_epc

    or      $s0, $zero, $zero
    ori     $s1, $zero, 1
    diag_arm .L3205_4_rec
.L3205_4_epc:
    beq     $zero, $zero, .L3205_4_rec
    tltu    $s0, $s1                /* 0 < 1 unsigned in BD -> trap */
.L3205_4_rec:
    trap_taken_rec .L3205_4_epc

    or      $s0, $zero, $zero
    addiu   $s1, $zero, -1
    diag_arm .L3205_5_rec
.L3205_5_epc:
    tge     $s0, $s1                /* 0 >= -1 signed -> trap */
.L3205_5_rec:
    trap_taken_rec .L3205_5_epc

    addiu   $s0, $zero, -1
    or      $s1, $zero, $zero
    diag_arm .L3205_6_rec
.L3205_6_epc:
    beq     $zero, $zero, .L3205_6_rec
    tgeu    $s0, $s1                /* 0xFFFF... >= 0 unsigned in BD -> trap */
.L3205_6_rec:
    trap_taken_rec .L3205_6_epc

    /* =====================================================================
     * 3206 (12): Register traps NOT TAKEN (6x 32-bit) + 64-bit trap tests (6x)
     * ===================================================================== */
    ori     $s0, $zero, 1
    ori     $s1, $zero, 2
    diag_arm .L3206_1
    teq     $s0, $s1
.L3206_1:
    trap_1w_rec

    ori     $s0, $zero, 5
    diag_arm .L3206_2
    tne     $s0, $s0
.L3206_2:
    trap_1w_rec

    or      $s0, $zero, $zero
    addiu   $s1, $zero, -1
    diag_arm .L3206_3
    tlt     $s0, $s1                /* 0 < -1 signed -> false */
.L3206_3:
    trap_1w_rec

    addiu   $s0, $zero, -1
    or      $s1, $zero, $zero
    diag_arm .L3206_4
    tltu    $s0, $s1                /* 0xFFFF... < 0 unsigned -> false */
.L3206_4:
    trap_1w_rec

    addiu   $s0, $zero, -1
    or      $s1, $zero, $zero
    diag_arm .L3206_5
    tge     $s0, $s1                /* -1 >= 0 signed -> false */
.L3206_5:
    trap_1w_rec

    or      $s0, $zero, $zero
    addiu   $s1, $zero, -1
    diag_arm .L3206_6
    tgeu    $s0, $s1                /* 0 >= 0xFFFF... unsigned -> false */
.L3206_6:
    trap_1w_rec

    /* 64-bit operands where low 32 bits are identical (0), upper 32 differ */
    load64  $s0, 0x00000001, 0x00000000  /* A = +2^32 */
    load64  $s1, 0x00000000, 0x00000000  /* B = 0 */
    load64  $s2, 0xFFFFFFFF, 0x00000000  /* C = -2^32 */

    diag_arm .L3206_7
    teq     $s0, $s1                /* A == B -> NOT taken */
.L3206_7:
    trap_1w_rec

    diag_arm .L3206_8
    tne     $s0, $s1                /* A != B -> TAKEN */
.L3206_8:
    trap_1w_rec

    diag_arm .L3206_9
    tlt     $s2, $s1                /* C < 0 signed 64b -> TAKEN */
.L3206_9:
    trap_1w_rec

    diag_arm .L3206_10
    tltu    $s0, $s2                /* 2^32 < 0xFFFFFFFF_00000000 unsigned -> TAKEN */
.L3206_10:
    trap_1w_rec

    diag_arm .L3206_11
    tge     $s0, $s1                /* +2^32 >= 0 signed -> TAKEN */
.L3206_11:
    trap_1w_rec

    diag_arm .L3206_12
    tgeu    $s1, $s0                /* 0 >= 2^32 unsigned -> NOT taken */
.L3206_12:
    trap_1w_rec

    /* =====================================================================
     * 3207 (12): Immediate traps TAKEN (TEQI, TNEI, TLTI, TLTIU(BD), TGEI, TGEIU(BD))
     * ===================================================================== */
    ori     $s0, $zero, 7
    diag_arm .L3207_1_rec
.L3207_1_epc:
    teqi    $s0, 7
.L3207_1_rec:
    trap_taken_rec .L3207_1_epc

    diag_arm .L3207_2_rec
.L3207_2_epc:
    tnei    $s0, 8
.L3207_2_rec:
    trap_taken_rec .L3207_2_epc

    addiu   $s0, $zero, -5
    diag_arm .L3207_3_rec
.L3207_3_epc:
    tlti    $s0, -1                 /* -5 < -1 signed -> trap */
.L3207_3_rec:
    trap_taken_rec .L3207_3_epc

    or      $s0, $zero, $zero
    diag_arm .L3207_4_rec
.L3207_4_epc:
    beq     $zero, $zero, .L3207_4_rec
    tltiu   $s0, -1                 /* 0 < sign_ext(-1)=0xFFFF... unsigned -> trap */
.L3207_4_rec:
    trap_taken_rec .L3207_4_epc

    or      $s0, $zero, $zero
    diag_arm .L3207_5_rec
.L3207_5_epc:
    tgei    $s0, -1                 /* 0 >= -1 signed -> trap */
.L3207_5_rec:
    trap_taken_rec .L3207_5_epc

    daddiu  $s0, $zero, -1          /* 0xFFFFFFFF_FFFFFFFF */
    diag_arm .L3207_6_rec
.L3207_6_epc:
    beq     $zero, $zero, .L3207_6_rec
    tgeiu   $s0, -1                 /* 0xFFFF... >= 0xFFFF... unsigned -> trap */
.L3207_6_rec:
    trap_taken_rec .L3207_6_epc

    /* =====================================================================
     * 3208 (6): Immediate traps NOT TAKEN (TEQI, TNEI, TLTI, TLTIU, TGEI, TGEIU)
     * ===================================================================== */
    ori     $s0, $zero, 7
    diag_arm .L3208_1
    teqi    $s0, 8
.L3208_1:
    trap_1w_rec

    diag_arm .L3208_2
    tnei    $s0, 7
.L3208_2:
    trap_1w_rec

    diag_arm .L3208_3
    tlti    $s0, -1                 /* 7 < -1 signed -> false */
.L3208_3:
    trap_1w_rec

    daddiu  $s0, $zero, -1
    diag_arm .L3208_4
    tltiu   $s0, 1                  /* 0xFFFF... < 1 unsigned -> false */
.L3208_4:
    trap_1w_rec

    addiu   $s0, $zero, -5
    diag_arm .L3208_5
    tgei    $s0, -1                 /* -5 >= -1 signed -> false */
.L3208_5:
    trap_1w_rec

    or      $s0, $zero, $zero
    diag_arm .L3208_6
    tgeiu   $s0, -1                 /* 0 >= 0xFFFF... unsigned -> false */
.L3208_6:
    trap_1w_rec

    /* =====================================================================
     * 3209 (10): Odd-vs-even V split, TLBWR with Wired=31, clean teardown
     * ===================================================================== */
    load32  $t0, 0xA0244000
    load32  $t1, 0xE0E01111
    sw      $t1, 0($t0)
    /* Even V=1 (PA 0x244000 -> PFN 0x244 -> 0x9117), Odd V=0 (0x9155) */
    tlb_write 6, 0x00000000, 0x10050000, 0x00009117, 0x00009155
    load32  $t0, 0x10050000
    lw      $t1, 0($t0)             /* even hit: 0xE0E01111 */
    save32  $t1

    diag_arm .L3209_rec
    load32  $t0, 0x10051000         /* odd page: V=0 -> TLBL Invalid (general vec=1, ExcCode=2) */
    lw      $t1, 0($t0)
.L3209_rec:
    sw      $zero, 0x08($s7)
    lw      $t1, 0x00($s7)          /* 1 */
    lw      $t2, 0x0C($s7)          /* 1 (general, NOT refill!) */
    lw      $t3, 0x10($s7)
    andi    $t3, $t3, 0x7C          /* 0x08 (ExcCode=2 TLBL) */
    save32  $t1
    save32  $t2
    save32  $t3

    /* TLBWR with Wired=31 -> deterministically writes slot 31! */
    load32  $t0, 0xA0245000
    load32  $t1, 0x55315531
    sw      $t1, 0($t0)
    ori     $t8, $zero, 31
    mtc0    $t8, $6                 /* Wired = 31 -> Random forced to 31 */
    mtc0    $zero, $5               /* PageMask = 0 */
    load32  $t8, 0x10060000
    mtc0    $t8, $10                /* EntryHi */
    load32  $t8, 0x00009157         /* PFN=0x245 -> 0x9140 | 0x17 = 0x9157 */
    mtc0    $t8, $2
    mtc0    $t8, $3
    nop
    nop
    nop
    tlbwr
    nop
    nop
    nop
    tlbp
    nop
    nop
    mfc0    $t1, $0                 /* 31 */
    load32  $t0, 0x10060000
    lw      $t2, 0($t0)             /* 0x55315531 */
    tlbr
    nop
    nop
    mfc0    $t3, $2                 /* 0x00009157 */
    mtc0    $zero, $6               /* restore Wired = 0 */
    save32  $t1
    save32  $t2
    save32  $t3

    /* Teardown: unmap all 32 TLB slots */
    mtc0    $zero, $5
    lui     $t8, 0x8000
    mtc0    $t8, $10
    mtc0    $zero, $2
    mtc0    $zero, $3
    or      $t1, $zero, $zero
    ori     $t2, $zero, 32
.Ltlb_clr:
    mtc0    $t1, $0
    nop
    nop
    tlbwi
    nop
    nop
    addiu   $t1, $t1, 1
    bne     $t1, $t2, .Ltlb_clr
    nop
    mtc0    $zero, $0

    /* Confirm 0x10060000 misses TLBP now */
    load32  $t8, 0x10060000
    mtc0    $t8, $10
    nop
    nop
    tlbp
    nop
    nop
    mfc0    $t1, $0
    lui     $t6, 0x8000
    and     $t1, $t1, $t6           /* 0x80000000 */
    save32  $t1

    /* Restore original exception vectors and verify bit-exact restoration */
    lui     $t2, 0x8000
    lw      $t4, 40($sp)
    lw      $t5, 44($sp)
    lw      $t6, 48($sp)
    lw      $t7, 52($sp)
    sw      $t4, 0x0000($t2)
    sw      $t5, 0x0004($t2)
    sw      $t6, 0x0180($t2)
    sw      $t7, 0x0184($t2)
    publish_vec $t2, 0x0000
    publish_vec $t2, 0x0180

    lui     $t2, 0xA000
    lw      $t3, 0x0000($t2)
    xor     $t4, $t4, $t3
    lw      $t3, 0x0004($t2)
    xor     $t5, $t5, $t3
    lw      $t3, 0x0180($t2)
    xor     $t6, $t6, $t3
    lw      $t3, 0x0184($t2)
    xor     $t7, $t7, $t3
    or      $t4, $t4, $t5
    or      $t6, $t6, $t7
    or      $t4, $t4, $t6
    save32  $t4                     /* 0 */

    mfc0    $t1, $12
    nop
    lw      $t2, 36($sp)
    xor     $t1, $t1, $t2
    save32  $t1                     /* 0 */

    /* Clear ExcDiag before returning to C */
    or      $t0, $s7, $zero
    ori     $t1, $zero, 16
.Ldiag_clr:
    sw      $zero, 0($t0)
    addiu   $t0, $t0, 4
    addiu   $t1, $t1, -1
    bne     $t1, $zero, .Ldiag_clr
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
    addiu   $sp, $sp, 64

.Ltlb_trampoline:
    j       .Ltlb_handler
    ori     $k0, $zero, 2           /* 0x8000_0000: refill */
    ori     $k0, $zero, 1           /* 0x8000_0180: general */

.Ltlb_handler:
    lui     $k1, 0xA03F
    ori     $k1, $k1, 0xE800
    sw      $k0, 0x28($k1)          /* save vec (1=general, 2=refill) in scratch */
    lw      $k0, 0x00($k1)          /* exc_count */
    bne     $k0, $zero, .Ltlb_inc
    nop

    /* Capture FIRST exception state before touching any CP0 reg */
    lw      $k0, 0x28($k1)
    sw      $k0, 0x0C($k1)          /* first_vec */
    mfc0    $k0, $13
    sw      $k0, 0x10($k1)          /* first_cause */
    mfc0    $k0, $14
    sw      $k0, 0x14($k1)          /* first_epc */
    mfc0    $k0, $8
    sw      $k0, 0x18($k1)          /* first_badvaddr */
    mfc0    $k0, $4
    sw      $k0, 0x1C($k1)          /* first_context */
    dmfc0   $k0, $20
    sw      $k0, 0x20($k1)          /* first_xcontext_lo */
    mfc0    $k0, $10
    sw      $k0, 0x24($k1)          /* first_entryhi */

.Ltlb_inc:
    lw      $k0, 0x00($k1)
    addiu   $k0, $k0, 1
    sw      $k0, 0x00($k1)
    lw      $k0, 0x08($k1)          /* recovery_pc */
    bne     $k0, $zero, .Ltlb_eret
    nop
    /* Fallback skip if recovery_pc == 0 */
    mfc0    $k0, $14
    addiu   $k0, $k0, 4
.Ltlb_eret:
    mtc0    $k0, $14
    nop
    nop
    nop
    eret
    nop
probe_tlbext_end:
