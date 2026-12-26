/*
 * Freestanding VR4300i boot entry (`_start` at 0x8000_0400) and exception
 * vector installer for rattlen64_litmus_c01_c10.z64.
 *
 * Works identically whether entered:
 *   - directly at 0x8000_0400 (rattlen64 `rom_runner`, CIC-6102 IPL3, libdragon IPL3)
 *   - via clean-room `ipl3_stub.S` at 0xA400_0040 (rattlen64 `nemu64_runner`)
 *
 * Performs full VR4300i silicon hygiene before calling `litmus_main`:
 *   1. Captures initial COP0 Status (`$s7`)
 *   2. Sets COP0 Status = 0x3400_0000 (CU0=1, CU1=1, FR=1, BEV=0, EXL=0, IE=0)
 *   3. Switches briefly to KSEG1 to invalidate all 512 I-cache & 512 D-cache lines
 *   4. Unmaps all 32 TLB entries (EntryHi = 0x8000_0000, EntryLo0/1 = 0, PageMask = 0)
 *   5. Installs exception trampoline at 0x8000_0000, 0x8000_0080, 0x8000_0180
 *      with explicit Hit_Writeback_D + Hit_Invalidate_I cache sync
 *   6. Clears .bss, sets stack at 0x803F_E000, resets PI status, calls litmus_main
 *   7. On return: emits EMUX XIOCTL_EXIT if EMUX was detected, then halts cleanly
 *      in `j . ; nop` (detected as `halt=self_loop` by `rom_runner`).
 */
    .section .text.boot, "ax"
    .set noreorder
    .set noat
    .globl _start

_start:
    /* 1. Capture boot COP0 Status before modifying it */
    mfc0  $s7, $12                  /* Status */
    nop

    /* 2. Establish deterministic VR4300i COP0 Status:
     *    CU0=1 (bit 28), CU1=1 (bit 29), FR=1 (bit 26), BEV=0, EXL=0, ERL=0, IE=0 */
    lui   $t0, 0x3400
    mtc0  $t0, $12                  /* Status = 0x3400_0000 */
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
    mtc0  $zero, $28                /* TagLo = 0 (Valid=0, Dirty=0, Tag=0) */
    mtc0  $zero, $29                /* TagHi = 0 */
    nop
    nop

    /* Invalidate all 512 I-cache lines (16 KiB, 32 B/line): CACHE 0x08 Index_Store_Tag_I */
    lui   $t0, 0x8000
    lui   $t1, 0x8000
    ori   $t1, $t1, 0x4000
.Licache_loop:
    cache 0x08, 0($t0)
    addiu $t0, $t0, 32
    bne   $t0, $t1, .Licache_loop
    nop

    /* Invalidate all 512 D-cache lines (8 KiB, 16 B/line): CACHE 0x09 Index_Store_Tag_D */
    lui   $t0, 0x8000
    lui   $t1, 0x8000
    ori   $t1, $t1, 0x2000
.Ldcache_loop:
    cache 0x09, 0($t0)
    addiu $t0, $t0, 16
    bne   $t0, $t1, .Ldcache_loop
    nop

    /* Return to KSEG0 cached execution */
    la    $t0, .Lpost_cache_k0
    jr    $t0
    nop

.Lpost_cache_k0:
    /* 4. Unmap all 32 TLB entries (mandatory on real N64 hardware) */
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

    /* 5. Install 4-word exception trampoline at 0x8000_0000, 0x8000_0080, 0x8000_0180 */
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
    cache 0x19, 0($t0)              /* Hit_Writeback_D */
    cache 0x10, 0($t0)              /* Hit_Invalidate_I */

    /* Vector 0x8000_0180 (General Exception: SYSCALL, FPE, etc.) */
    lui   $t0, 0x8000
    ori   $t0, $t0, 0x0180
    sw    $t5, 0($t0)
    sw    $t6, 4($t0)
    sw    $t7, 8($t0)
    sw    $t8, 12($t0)
    cache 0x19, 0($t0)              /* Hit_Writeback_D */
    cache 0x10, 0($t0)              /* Hit_Invalidate_I */

    /* 6. Clear .bss */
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

    /* Reset PI DMA status & clear PI IRQ */
    lui   $t0, 0xA460
    ori   $t1, $zero, 3
    sw    $t1, 0x0010($t0)

    /* Clear uncached exception diagnostic area at 0xA03F_E800 (16 words) */
    lui   $t0, 0xA03F
    ori   $t0, $t0, 0xE800
    ori   $t1, $zero, 16
.Lexcdiag_clr:
    sw    $zero, 0($t0)
    addiu $t0, $t0, 4
    addiu $t1, $t1, -1
    bne   $t1, $zero, .Lexcdiag_clr
    nop

    /* Set stack pointer at 0x803F_E000 (safe inside 4 MiB RDRAM, below mailbox) */
    lui   $sp, 0x803F
    ori   $sp, $sp, 0xE000

    /* Call C driver: litmus_main(uint32_t boot_status) */
    move  $a0, $s7
    jal   litmus_main
    nop

    /* 7. If EMUX emulator extension is present, signal clean headless exit */
    jal   litmus_emux_detect
    nop
    beq   $v0, $zero, .Lhalt_loop
    nop
    .word 0x4200006C                /* EMUX XIOCTL_EXIT (inert on real VR4300i) */
    nop

    /* Clean self-loop halt (`j . ; nop` recognized by rattlen64 `rom_runner`) */
.Lhalt_loop:
    j     .Lhalt_loop
    nop

    /* 4-word trampoline copied to 0x8000_0000 / 0x8000_0080 / 0x8000_0180 */
    .balign 16
exc_vector_trampoline:
    lui   $k0, %hi(litmus_exc_handler)
    addiu $k0, $k0, %lo(litmus_exc_handler)
    jr    $k0
    nop
