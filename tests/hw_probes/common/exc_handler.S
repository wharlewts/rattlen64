/*
 * Handwritten MIPS assembly exception handler and low-level CP0/EMUX helpers
 * for rattlen64 hardware probe ROMs.
 *
 * Exception handler invariants:
 *   - Uses ONLY $k0 ($26) and $k1 ($27) + ExcDiag at physical 0x003F_E800.
 *   - Saves Cause ($13), EPC ($14), Status ($12), BadVAddr ($8), Count ($9)
 *     BEFORE modifying ANY CP0 register.
 *   - Preserves FIRST fault (exc_count == 0 writes first_*; never overwritten
 *     by nested/subsequent faults).
 *   - Bounds re-entry via ExcDiag.max_exc (+0x04); sets overflowed (+0x34) = 1
 *     if exc_count > max_exc.
 *   - If ExcDiag.recovery_pc (+0x08) != 0, sets EPC = recovery_pc and executes
 *     ERET cleanly (works identically for BD=0 and BD=1 branch-delay faults).
 *
 * ExcDiag layout (64 bytes) at KSEG1 0xA03F_E800 or KSEG0 0x803F_E800 for T12.
 *   +0x00 exc_count
 *   +0x04 max_exc
 *   +0x08 recovery_pc
 *   +0x0C first_cause
 *   +0x10 first_epc
 *   +0x14 first_status
 *   +0x18 first_badvaddr
 *   +0x1C first_count
 *   +0x20 last_cause
 *   +0x24 last_epc
 *   +0x28 last_status
 *   +0x2C last_badvaddr
 *   +0x30 last_count
 *   +0x34 overflowed
 *   +0x38 reserved0
 *   +0x3C reserved1
 */
    .section .text
    .set noreorder
    .set noat

    .globl probe_exc_handler
    .globl probe_emux_detect
    .globl probe_emux_xlog
    .globl probe_emux_exit
    .globl probe_read_count
    .globl probe_read_compare
    .globl probe_write_compare
    .globl probe_read_cause
    .globl probe_read_status

/* =========================================================================
 * General & TLB Exception Handler (uses ONLY $k0/$k1 and ExcDiag)
 * ========================================================================= */
    .balign 16
probe_exc_handler:
    /* The linker symbol holds the 16-bit LUI immediate itself. */
    lui   $k1, %lo(probe_excdiag_hi)
    ori   $k1, $k1, 0xE800          /* Same mapping as the arming kernel */

    /* If exc_count == 0, capture FIRST fault before touching any CP0 reg */
    lw    $k0, 0x00($k1)
    bne   $k0, $zero, .Lexc_save_last
    nop

    mfc0  $k0, $13                  /* Cause */
    sw    $k0, 0x0C($k1)            /* first_cause */
    mfc0  $k0, $14                  /* EPC */
    sw    $k0, 0x10($k1)            /* first_epc */
    mfc0  $k0, $12                  /* Status */
    sw    $k0, 0x14($k1)            /* first_status */
    mfc0  $k0, $8                   /* BadVAddr */
    sw    $k0, 0x18($k1)            /* first_badvaddr */
    mfc0  $k0, $9                   /* Count */
    sw    $k0, 0x1C($k1)            /* first_count */

.Lexc_save_last:
    /* Always snapshot LAST fault */
    mfc0  $k0, $13                  /* Cause */
    sw    $k0, 0x20($k1)            /* last_cause */
    mfc0  $k0, $14                  /* EPC */
    sw    $k0, 0x24($k1)            /* last_epc */
    mfc0  $k0, $12                  /* Status */
    sw    $k0, 0x28($k1)            /* last_status */
    mfc0  $k0, $8                   /* BadVAddr */
    sw    $k0, 0x2C($k1)            /* last_badvaddr */
    mfc0  $k0, $9                   /* Count */
    sw    $k0, 0x30($k1)            /* last_count */

    /* Increment exc_count */
    lw    $k0, 0x00($k1)
    addiu $k0, $k0, 1
    sw    $k0, 0x00($k1)

    /* Bound re-entry: if max_exc != 0 && exc_count > max_exc -> overflowed=1 */
    lw    $k1, 0x04($k1)            /* $k1 = max_exc */
    beq   $k1, $zero, .Lexc_recover
    nop
    sltu  $k0, $k1, $k0             /* $k0 = (max_exc < exc_count) */
    beq   $k0, $zero, .Lexc_recover
    nop

    /* Re-entry bound exceeded: flag overflowed = 1 */
    lui   $k1, %lo(probe_excdiag_hi)
    ori   $k1, $k1, 0xE800
    ori   $k0, $zero, 1
    sw    $k0, 0x34($k1)            /* overflowed = 1 */
    lw    $k0, 0x08($k1)            /* recovery_pc */
    bne   $k0, $zero, .Lexc_set_epc_eret
    nop
.Lexc_bounded_halt:
    j     .Lexc_bounded_halt
    nop

.Lexc_recover:
    lui   $k1, %lo(probe_excdiag_hi)
    ori   $k1, $k1, 0xE800
    lw    $k0, 0x08($k1)            /* recovery_pc */
    bne   $k0, $zero, .Lexc_set_epc_eret
    nop

    /* Fallback when recovery_pc == 0: skip faulting instruction (+8 if BD=1) */
    mfc0  $k1, $13                  /* Cause (bit 31 = BD) */
    mfc0  $k0, $14                  /* EPC */
    bltz  $k1, .Lexc_bd_skip
    addiu $k0, $k0, 4               /* non-BD: EPC + 4 */
    j     .Lexc_set_epc_eret
    nop
.Lexc_bd_skip:
    addiu $k0, $k0, 4               /* BD: EPC + 8 skips branch + delay slot */

.Lexc_set_epc_eret:
    mtc0  $k0, $14                  /* EPC = recovery target */
    nop
    nop
    nop
    eret
    nop

/* =========================================================================
 * EMUX emulator extension helpers (inert on real VR4300i silicon)
 * ========================================================================= */
/* uint32_t probe_emux_detect(void); -> nonzero on EMUX (0x20 on rattlen64) */
    .balign 4
probe_emux_detect:
    addiu $t0, $zero, 0             /* $8 = 0 */
    .word 0x42800060                /* EMUX XDETECT ($8 = supported ext mask) */
    jr    $ra
    move  $v0, $t0

/* void probe_emux_xlog(const char *ptr, uint32_t len); */
    .balign 4
probe_emux_xlog:
    move  $t0, $a0                  /* $8 = ptr */
    move  $t1, $a1                  /* $9 = len */
    .word 0x42848065                /* EMUX XLOG ($8=ptr, $9=len) */
    jr    $ra
    nop

/* void probe_emux_exit(void); */
    .balign 4
probe_emux_exit:
    .word 0x4200006C                /* EMUX XIOCTL_EXIT */
    nop
    jr    $ra
    nop

/* =========================================================================
 * Minimal CP0 register accessors (outside measured probe regions)
 * ========================================================================= */
probe_read_count:
    mfc0  $v0, $9
    jr    $ra
    nop

probe_read_compare:
    mfc0  $v0, $11
    jr    $ra
    nop

probe_write_compare:
    mtc0  $a0, $11
    nop
    nop
    jr    $ra
    nop

probe_read_cause:
    mfc0  $v0, $13
    jr    $ra
    nop

probe_read_status:
    mfc0  $v0, $12
    jr    $ra
    nop
