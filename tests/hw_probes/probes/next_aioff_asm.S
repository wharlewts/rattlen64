/* UNPINNED first-read timing, SDK 5.2 rcp.h lines 609-658.
 * https://ultra64.ca/files/documentation/online-manuals/man-v5-2/allman52/header/rcp.htm
 * AIOFF bit 0 reads LEN first, bit 1 enables an existing descriptor,
 * Profiles 0..31 use bit 2 for an 8192-iteration rather than 64-iteration hold.
 * Profiles 32..43 use the short hold and vary only the warm trial 15 branch.
 * Each measurement starts empty and ends after a bounded idle poll.
 * Abort before writing CONTROL if idle cannot be established.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_aioff
    .globl probe_aioff_end

    .macro idle
    addiu $t9, $t9, 1
    lui   $t5, 16
1:  lw    $t3, 12($t0)
    and   $t6, $t3, $t4
    beq   $t6, $zero, 2f
    addiu $t5, $t5, -1
    bne   $t5, $zero, 1b
    nop
    b     .Lstop
    nop
2:
    .endm

    .macro pack offset
    and   $t3, $t3, $t4
    andi  $t6, $t6, 4
    or    $t3, $t3, $t6
    sll   $t5, $t5, 3
    or    $t3, $t3, $t5
    sw    $t3, \offset($a0)
    .endm

    .macro control offset
    lw    $t3, 12($t0)
    lw    $t5, 4($t0)
    lw    $t6, 8($t1)
    pack  \offset
    .endm

probe_aioff:
    or    $v0, $a0, $zero
    lui   $t0, 0xa450
    lui   $t1, 0xa430
    lui   $t4, 0xc000
    ori   $t4, $t4, 1
    or    $t9, $zero, $zero
    idle
    sw    $zero, 8($t0)
    sw    $zero, 12($t0)
    and   $t3, $t3, $t4
    sw    $t3, 4($v0)
    lw    $t3, 8($t1)
    andi  $t3, $t3, 4
    sw    $t3, 8($v0)

    /* Clear a maximum length of silence before the first submission. */
    lui   $t2, 0xa02a
    lui   $t5, 1
1:  sw    $zero, 0($t2)
    addiu $t5, $t5, -1
    bne   $t5, $zero, 1b
    addiu $t2, $t2, 4
    sync
    lui   $t2, 0x002a
    ori   $t3, $zero, 1519
    sw    $t3, 16($t0)
    ori   $t3, $zero, 15
    sw    $t3, 20($t0)
    addiu $a0, $v0, 16
#if AIOFF >= 32
    xori  $t7, $a1, 1
#endif
    or    $a1, $zero, $zero

.Ltrial:
    /* Leave time to empty an earlier prefetch, even on the shortest hold. */
    ori   $t5, $zero, 8192
1:  addiu $t5, $t5, -1
    bne   $t5, $zero, 1b
    nop
    sw    $zero, 12($t0)
    control 0
    sw    $t2, 0($t0)
    ori   $a2, $zero, 8
    ori   $a3, $zero, 1
#if AIOFF & 2
    sw    $a2, 4($t0)
#else
    sw    $a3, 8($t0)
#endif
    control 4
#if AIOFF < 32 && (AIOFF & 4)
    ori   $t5, $zero, 8192
#else
    ori   $t5, $zero, 64
#endif
1:  addiu $t5, $t5, -1
    bne   $t5, $zero, 1b
    nop
    control 8
    sw    $zero, 12($t0)

    /* The trigger is always at the same PC, in the JR delay slot.
     * Enter zero to 23 resident NOPs before the first uncached read. */
    lui   $t8, %hi(.Lmeasure)
    addiu $t8, $t8, %lo(.Lmeasure)
    cache 0x14, -92($t8)
    cache 0x14, -60($t8)
    cache 0x14, -28($t8)
    cache 0x14, 4($t8)
    sync
#if AIOFF >= 32
    /* Preserve the primer and all earlier trial paths. The second
     * branch changes by just one displacement byte. */
    ori   $v1, $zero, 0x4149
    xori  $t6, $a1, 15
    or    $t6, $t6, $t7
    bne   $t6, $zero, .Lphase_end
    nop
    b     .Lphase_end - 4 * ((AIOFF - 32) / 4)
    nop
    .rept 8
    nop
    .endr
.Lphase_end:
#elif AIOFF >= 8
    /* One matched line. Only the displacement changes with phase. */
    nop
    nop
    nop
    nop
    b     .Lphase_end - 4 * ((AIOFF / 8) - 1)
    nop
    nop
    nop
.Lphase_end:
#endif
    sll   $t5, $a1, 2
    subu  $t8, $t8, $t5
#if AIOFF >= 32
    nop
#else
    ori   $v1, $zero, 0x4149
#endif
    jr    $t8
#if AIOFF & 2
    sw    $a3, 8($t0)
#else
    sw    $a2, 4($t0)
#endif
    .rept 23
    nop
    .endr
.Lmeasure:
#if AIOFF & 1
    lw    $t5, 4($t0)
    lw    $t3, 12($t0)
#else
    lw    $t3, 12($t0)
    lw    $t5, 4($t0)
#endif
    lw    $t6, 8($t1)
    or    $v1, $zero, $zero
    pack  12
    idle
    sw    $zero, 8($t0)
    sw    $zero, 12($t0)
    control 16
    addiu $a1, $a1, 1
    sltiu $t3, $a1, 24
    bne   $t3, $zero, .Ltrial
    addiu $a0, $a0, 20

    lui   $t9, 0x4149
    ori   $t9, $t9, 0x4f31
.Lstop:
    sw    $zero, 12($t0)
    lw    $t3, 12($t0)
    and   $t3, $t3, $t4
    sw    $t3, 12($v0)
    jr    $ra
    sw    $t9, 0($v0)
probe_aioff_end:
