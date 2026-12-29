/* Count phase follow-up. Replace w20_hazards1 at 80000d40..80000f1f. Timing UNPINNED.
 * SGI R4300i rev 0.3 pp. 4, 8, 12.
 * https://datasheets.chipdb.org/MIPS/R4300i_datasheet.pdf
 * No stores, CACHE operations or MTC0 within the measurement loop.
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
    ori    $a2, $zero, REQUEST_VALUE
    ori    $a3, $zero, OTHER_VALUE
    ori    $v1, $zero, PRIME_VALUE
    ori    $t0, $zero, 32
    ori    $1, $zero, 1
    .rept 6
    nop
    .endr

1:  /* da0. Clear all accumulators before each pass. */
    ori    $t7, $zero, 0
    ori    $t8, $zero, 0
    ori    $t9, $zero, 0
    ori    $v0, $zero, 0
    .rept 4
    nop
    .endr

2:  /* dc0. Prime the target or the other tag, always at offset zero. */
    lw     $t5, PRIME($a1)
    nop
    xor    $t5, $t5, $v1
    or     $v0, $v0, $t5
    .rept 4
    nop
    .endr
    mfc0   $t1, $9             /* de0, S0 */
.if MARK
    mfc0   $t5, $9             /* de4, S1 */
    mfc0   $t6, $9             /* de8, S2 */
.else
    nop
    nop
.endif
    nop
    lw     $t2, REQUEST($a1)
    xor    $t2, $t2, $a2
    or     $v0, $v0, $t2
.if MARK
    subu   $t5, $t5, $t1       /* D1 = S1 - S0 */
.if PAD
    subu   $t6, $t6, $t1
    mfc0   $t3, $9             /* e04 */
.else
    mfc0   $t3, $9             /* e00 */
    subu   $t6, $t6, $t1
.endif
    xori   $t6, $t6, 1         /* S2 - S0 must be 1 */
    or     $t9, $t9, $t6
    srl    $t2, $t5, 1         /* D1 must be 0 or 1 */
    or     $t9, $t9, $t2
.else
    nop
    mfc0   $t3, $9
    .rept 5
    nop
    .endr
.endif
    lw     $t4, OTHER($a1)
.if MARK
    addu   $t8, $t8, $t5       /* ones tally, untrusted on any error */
.else
    nop
.endif
    xor    $t4, $t4, $a3
    or     $v0, $v0, $t4
    subu   $t6, $t3, $t1
    addu   $t7, $t7, $t6
.if EXTRA
    nop                        /* e30, outside the interval */
.endif
    addiu  $t0, $t0, -1
    bne    $t0, $zero, 2b
    nop
    beq    $1, $zero, 3f
    nop
    ori    $t0, $zero, 2048
    beq    $zero, $zero, 1b
    ori    $1, $zero, 0
3:
    sw     $t7, 0($a0)
    sw     $t8, 4($a0)
    sw     $t9, 8($a0)
    sw     $v0, 12($a0)
    jr     $ra
    nop
    .rept 46-EXTRA
    nop
    .endr
