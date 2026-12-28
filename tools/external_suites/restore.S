/* Handwritten replacement for 0x80000e64..0x80000eac in Window 22 base.
 * VR4300 CP0, https://hack64.net/docs/VR43XX.pdf sections 6 and 7.
 * Timing UNPINNED. No relocations, stores, external jumps or Status writes.
 * Assemble big endian with -mabi=32 so register names map to the o32 ABI.
 */
.set noreorder
.set noat
.set nomacro
.text
.if UPPER >= 0
    lui   $t3, UPPER
    addiu $t0, $t3, -DISTANCE
    mfc0  $t2, $9
    mtc0  $t3, $11
.else
    addiu $t0, $zero, -DISTANCE
    ori   $t1, $zero, PASSES
    mfc0  $t2, $9
1:
    nop
.endif
    mtc0  $t0, $9
    mfc0  $t3, $9
    mfc0  $t4, $9
    mfc0  $t5, $9
    mfc0  $t6, $9
.if UPPER >= 0
    nop
.else
    addiu $t1, $t1, -1
.endif
.if BRANCH
    bne   $t1, $zero, 1b
.else
    nop
.endif
    /* Slot 7 is the branch delay slot. Slot 14 samples Cause. */
.irp slot,7,8,9,10,11,12,13
.if \slot == GAP
    mtc0  $t2, $9
.elseif \slot == ACK
    mtc0  $zero, $11
.elseif \slot == SAMPLE
.if CAUSE
    mfc0  $t7, $13
.else
    mfc0  $t7, $9
.endif
.else
    nop
.endif
.endr
    mfc0  $t8, $13
