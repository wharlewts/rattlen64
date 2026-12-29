/* Window 20 replacement, 0x80000d40..0x80000f1f. Timing UNPINNED.
 * https://datasheets.chipdb.org/MIPS/R4300i_datasheet.pdf
 * Two 40-word arms. Move one NOP across the end triple in each padded arm.
 * No branch, store, CACHE or MTC0 between the Count endpoints.
 */
.set noreorder
.set noat
.set nomacro
.text
    lui    $a1, 0x8020
    lui    $t0, 0xa020
    cache  0x11, 0x0c40($a1)
    cache  0x11, 0x2c40($a1)
    ori    $t1, $zero, 0x1357
    ori    $t2, $zero, 0x2468
    ori    $t3, $zero, 0x369a
    ori    $t4, $zero, 0x48cd
    sw     $t1, 0x0c40($t0)
    sw     $t2, 0x0c48($t0)
    sw     $t3, 0x2c40($t0)
    sw     $t4, 0x2c48($t0)
    sync
    ori    $a2, $zero, 0x1357
    ori    $a3, $zero, 0x2468
    ori    $v1, $zero, PRIME_VALUE
    ori    $t0, $zero, 64      /* 32 pairs of warmups */
    ori    $1, $zero, 1
    nop
    nop
reset_sums:
    ori    $t7, $zero, 0
    ori    $t8, $zero, 0
    ori    $t9, $zero, 0
    ori    $v0, $zero, 0
    nop

.macro arm total, pad, target
    lw     $t5, PRIME($a1)
    nop
    xor    $t5, $t5, $v1
    or     $v0, $v0, $t5
    nop
    addiu  $t0, $t0, -1
    nop
    mfc0   $t1, $9             /* S0 at dc0 or e60 */
    mfc0   $t5, $9
    mfc0   $t6, $9
    nop
    lw     $t2, 0x0c40($a1)
    xor    $t2, $t2, $a2
    or     $v0, $v0, $t2
    subu   $t6, $t6, $t1
.if \pad
    nop
.endif
    mfc0   $t3, $9             /* E0 at de0 or e80, plus 4 when padded */
    mfc0   $t4, $9
    mfc0   $t2, $9
.if !\pad
    nop
.endif
    /* Sticky S2-S0 and E2-E0 checks against 1, S1-S0 and E1-E0 against {0,1}. */
    xori   $t6, $t6, 1
    or     $t9, $t9, $t6
    subu   $t6, $t5, $t1
    srl    $t6, $t6, 1
    or     $t9, $t9, $t6
    subu   $t6, $t2, $t3
    xori   $t6, $t6, 1
    or     $t9, $t9, $t6
    subu   $t6, $t4, $t3
    srl    $t6, $t6, 1
    or     $t9, $t9, $t6
    addu   $t1, $t1, $t5
    addu   $t3, $t3, $t4
    subu   $t6, $t3, $t1
    addu   \total, \total, $t6
    lw     $t4, 0x0c48($a1)
    nop
    xor    $t4, $t4, $a3
    or     $v0, $v0, $t4
    bne    $t0, $zero, \target
    nop
.endm
first_arm:
    arm $t7, PAD0, second_arm
second_arm:
    arm $t8, PAD1, first_arm
    beq    $1, $zero, finish
    nop
    ori    $t0, $zero, 4096
    beq    $zero, $zero, reset_sums
    ori    $1, $zero, 0
finish:
    sw     $t7, 0($a0)
    sw     $t8, 4($a0)
    sw     $t9, 8($a0)
    sw     $v0, 12($a0)
    jr     $ra
    nop
    .rept 4
    nop
    .endr
