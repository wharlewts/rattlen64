/*
 * Freestanding VR4300i boot entry (`_start` at 0x8000_0400) for rattlen64
 * hardware differential probe ROMs.
 *
 * Responsibilities (in exact order):
 *   1. Capture initial COP0 Status ($s7) and IPL3 reset_type ($s6) from
 *      SP DMEM byte 10 (0xA400_000A) via 32-bit aligned load at 0xA400_0008
 *      BEFORE touching DMEM. Preserves raw byte so invalid values are caught.
 *   2. Establish deterministic VR4300i COP0 Status = 0x3400_0000
 *      (CU0=1, CU1=1, FR=1, BEV=0, EXL=0, ERL=0, IE=0), clear Cause/Watch.
 *   3. Jump to KSEG1 alias and invalidate all 512 I-cache + 512 D-cache lines.
 *   4. Probe physical RDRAM size (8 MiB = 0x0080_0000 vs 4 MiB = 0x0040_0000)
 *      via uncached KSEG1 sentinel/aliasing test at 0xA03F_FFF0 vs 0xA07F_FFF0.
 *   5. Unmap all 32 TLB entries (mandatory on real N64 hardware).
 *   6. Clear MI interrupt mask (0xA430_000C = 0x0555) and PI status.
 *   7. Install exception trampoline at 0x8000_0000, 0x8000_0080, 0x8000_0180
 *      with Hit_Writeback_D + Hit_Invalidate_I cache sync.
 *   8. Clear .bss and uncached ExcDiag (0xA03F_E800, 16 words).
 *   9. Set $sp = 0x803F_E000 and call probe_main(boot_status, reset_type, ram_bytes).
 *  10. On return: if EMUX present, emit XIOCTL_EXIT (0x4200_006C), then halt
 *      cleanly in `j . ; nop`.
 */
    .section .text.boot, "ax"
    .set noreorder
    .set noat
    .globl _start

_start:
    /* 1a. Capture initial COP0 Status before modifying it */
    mfc0  $s7, $12                  /* $s7 = boot_status */
    nop

    /* 1b. Capture IPL3 reset_type from SP DMEM byte 10 (0xA400_000A) BEFORE
     *     modifying DMEM. Use 32-bit aligned load at 0xA400_0008 (required on
     *     real N64 SP DMEM hardware); byte 10 is bits [15:8] in big-endian. */
    lui   $t0, 0xA400
    lw    $t1, 0x0008($t0)
    srl   $s6, $t1, 8
    andi  $s6, $s6, 0xFF            /* $s6 = reset_type raw byte (0=cold, 1=warm) */

    /* 2. Deterministic VR4300i COP0 Status = 0x3400_0000
     *    (CU0=1, CU1=1, FR=1, CU2=0, BEV=0, EXL=0, ERL=0, IE=0) */
    lui   $t0, 0x3400
    mtc0  $t0, $12                  /* Status */
    mtc0  $zero, $13                /* Cause = 0 */
    mtc0  $zero, $18                /* WatchLo = 0 */
    mtc0  $zero, $19                /* WatchHi = 0 */
    nop
    nop
    nop

    /* 3. Jump to KSEG1 alias before invalidating I-cache and D-cache */
    la    $t0, .Lcache_init_k1
    lui   $t1, 0x2000
    or    $t0, $t0, $t1
    jr    $t0
    nop

.Lcache_init_k1:
    mtc0  $zero, $28                /* TagLo = 0 */
    mtc0  $zero, $29                /* TagHi = 0 */
    nop
    nop

    /* Invalidate all 512 I-cache lines (16 KiB, 32 B/line): Index_Store_Tag_I */
    lui   $t0, 0x8000
    lui   $t1, 0x8000
    ori   $t1, $t1, 0x4000
.Licache_loop:
    cache 0x08, 0($t0)
    addiu $t0, $t0, 32
    bne   $t0, $t1, .Licache_loop
    nop

    /* Invalidate all 512 D-cache lines (8 KiB, 16 B/line): Index_Store_Tag_D */
    lui   $t0, 0x8000
    lui   $t1, 0x8000
    ori   $t1, $t1, 0x2000
.Ldcache_loop:
    cache 0x09, 0($t0)
    addiu $t0, $t0, 16
    bne   $t0, $t1, .Ldcache_loop
    nop

    /* 4. Safely probe RDRAM size (8 MiB vs 4 MiB) via uncached KSEG1.
     *    Guards against both open-bus data hold and 4 MiB address aliasing. */
    lui   $t0, 0xA03F
    ori   $t0, $t0, 0xFFF0          /* 4 MiB top scratch */
    lui   $t1, 0xA07F
    ori   $t1, $t1, 0xFFF0          /* 8 MiB top scratch */

    lui   $t2, 0x5A5A
    ori   $t2, $t2, 0x3C3C          /* pattern A */
    lui   $t3, 0xA5A5
    ori   $t3, $t3, 0xC3C3          /* pattern B */
    lui   $t4, 0x1357
    ori   $t4, $t4, 0x9BDF          /* bus-breaker pattern */

    sw    $t2, 0($t0)               /* [4MB] = A */
    sw    $t3, 0($t1)               /* [8MB] = B */
    sw    $t4, 4($t1)               /* break open-bus capacitance */

    lw    $t5, 0($t1)               /* read [8MB] */
    lw    $t6, 0($t0)               /* read [4MB] (detects aliasing) */

    lui   $s5, 0x0040               /* default ram_bytes = 4 MiB (0x0040_0000) */
    bne   $t5, $t3, .Lram_probe_done
    nop
    bne   $t6, $t2, .Lram_probe_done
    nop

    /* Second pattern confirmation on 8 MiB bank */
    lui   $t7, 0x3C3C
    ori   $t7, $t7, 0x5A5A
    sw    $t7, 0($t1)
    sw    $zero, 4($t1)
    lw    $t5, 0($t1)
    bne   $t5, $t7, .Lram_probe_done
    nop
    lui   $s5, 0x0080               /* confirmed ram_bytes = 8 MiB (0x0080_0000) */

.Lram_probe_done:
    sw    $zero, 0($t0)
    sw    $zero, 0($t1)
    sw    $zero, 4($t1)

    /* Return to KSEG0 cached execution */
    la    $t0, .Lpost_cache_k0
    jr    $t0
    nop

.Lpost_cache_k0:
    /* 5. Unmap all 32 TLB entries (mandatory on real N64 hardware) */
    mtc0  $zero, $5                 /* PageMask = 0 (4 KiB) */
    mtc0  $zero, $6                 /* Wired = 0 */
    lui   $t0, 0x8000
    mtc0  $t0, $10                  /* EntryHi = 0x8000_0000 (unmatchable KSEG0) */
    mtc0  $zero, $2                 /* EntryLo0 = 0 */
    mtc0  $zero, $3                 /* EntryLo1 = 0 */
    ori   $t1, $zero, 0
    ori   $t2, $zero, 32
.Ltlb_clear_loop:
    mtc0  $t1, $0                   /* Index = i */
    nop
    nop
    tlbwi
    nop
    nop
    addiu $t1, $t1, 1
    bne   $t1, $t2, .Ltlb_clear_loop
    nop

    /* 6. Clear all MI interrupt mask bits and reset PI DMA/IRQ status */
    lui   $t0, 0xA430
    ori   $t1, $zero, 0x0555        /* clear SP|SI|AI|VI|PI|DP masks */
    sw    $t1, 0x000C($t0)          /* MI_INTR_MASK */

    lui   $t0, 0xA460
    ori   $t1, $zero, 3
    sw    $t1, 0x0010($t0)          /* PI_STATUS = RESET | CLR_INTR */

    /* 7. Install 4-word exception trampoline at 0x8000_0000, 0x8000_0080, 0x8000_0180 */
    la    $t4, exc_vector_trampoline
    lw    $t5, 0($t4)
    lw    $t6, 4($t4)
    lw    $t7, 8($t4)
    lw    $t8, 12($t4)

    /* Vector 0x8000_0000 (TLB Refill) */
    lui   $t0, 0x8000
    sw    $t5, 0($t0)
    sw    $t6, 4($t0)
    sw    $t7, 8($t0)
    sw    $t8, 12($t0)
    cache 0x19, 0($t0)              /* Hit_Writeback_D */
    cache 0x10, 0($t0)              /* Hit_Invalidate_I */

    /* Vector 0x8000_0080 (XTLB Refill) */
    ori   $t0, $t0, 0x0080
    sw    $t5, 0($t0)
    sw    $t6, 4($t0)
    sw    $t7, 8($t0)
    sw    $t8, 12($t0)
    cache 0x19, 0($t0)
    cache 0x10, 0($t0)

    /* Vector 0x8000_0180 (General Exception) */
    lui   $t0, 0x8000
    ori   $t0, $t0, 0x0180
    sw    $t5, 0($t0)
    sw    $t6, 4($t0)
    sw    $t7, 8($t0)
    sw    $t8, 12($t0)
    cache 0x19, 0($t0)
    cache 0x10, 0($t0)

    /* 8a. Clear .bss */
    la    $t0, _bss_start
    la    $t1, _bss_end
    beq   $t0, $t1, .Lbss_done
    nop
.Lbss_loop:
    sw    $zero, 0($t0)
    addiu $t0, $t0, 4
    bne   $t0, $t1, .Lbss_loop
    nop
.Lbss_done:

    /* 8b. Clear uncached ExcDiag struct at 0xA03F_E800 (16 words = 64 B) */
    lui   $t0, 0xA03F
    ori   $t0, $t0, 0xE800
    ori   $t1, $zero, 16
.Lexcdiag_clr:
    sw    $zero, 0($t0)
    addiu $t0, $t0, 4
    addiu $t1, $t1, -1
    bne   $t1, $zero, .Lexcdiag_clr
    nop

    /* Zero $k0/$k1 before entering C driver */
    move  $k0, $zero
    move  $k1, $zero

    /* 9. Set stack pointer at 0x803F_E000 and call probe_main(boot_status, reset_type, ram_bytes) */
    lui   $sp, 0x803F
    ori   $sp, $sp, 0xE000

    move  $a0, $s7                  /* arg0: boot_status */
    move  $a1, $s6                  /* arg1: reset_type */
    move  $a2, $s5                  /* arg2: ram_bytes */
    jal   probe_main
    nop

    /* 10. If EMUX emulator extension is present, signal clean headless exit */
    jal   probe_emux_detect
    nop
    beq   $v0, $zero, .Lhalt_loop
    nop
    .word 0x4200006C                /* EMUX XIOCTL_EXIT (inert on real VR4300i) */
    nop

.Lhalt_loop:
    j     .Lhalt_loop
    nop

    /* 4-word trampoline copied to 0x8000_0000 / 0x8000_0080 / 0x8000_0180 */
    .balign 16
exc_vector_trampoline:
    lui   $k0, %hi(probe_exc_handler)
    addiu $k0, $k0, %lo(probe_exc_handler)
    jr    $k0
    nop
