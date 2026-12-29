/* Paired Count sums with guarded VI activity. Replace w20_hazards1 at 80000d40..80000f1f. Timing UNPINNED.
 * SGI R4300i rev 0.3 pp. 4, 8, 12.
 * https://datasheets.chipdb.org/MIPS/R4300i_datasheet.pdf
 * No stores, CACHE operations or MTC0 within the measurement loop.
 */
.set noreorder
.set noat
.set nomacro
.text
    lui    $a1, REQUEST_K0
    lui    $t0, REQUEST_K1
    lui    $t7, PRIME_K0
    cache  0x11, LINE($a1)
    cache  0x11, SECOND($t7)
    lui    $t7, PRIME_K1
    ori    $t1, $zero, 0x1357
    ori    $t2, $zero, 0x2468
    ori    $t3, $zero, 0x369a
    ori    $t4, $zero, 0x48cd
    sw     $t1, LINE($t0)
    sw     $t2, LINE+8($t0)
    sw     $t3, SECOND($t7)
    sw     $t4, SECOND+8($t7)
    sync
    ori    $a2, $zero, REQUEST_VALUE
    ori    $a3, $zero, OTHER_VALUE
    ori    $v1, $zero, PRIME_VALUE
    ori    $t0, $zero, 32
    ori    $1, $zero, 1
    /* Save the whole VI_CTRL in caller-saved HI. No HI/LO consumer in the loop.
     * https://n64.readthedocs.io/#video-interface */
    lui    $t1, 0xa440
    lw     $t2, 0($t1)
    beq    $zero, $zero, setup_vi
    nop
1:  /* da0. Clear all accumulators before each pass. */
    ori    $t7, $zero, 0
    ori    $t8, $zero, 0
    ori    $t9, $zero, 0
    ori    $v0, $zero, 0
    .rept 4
    nop
    .endr

2:  /* dc0. Prime the target or the other tag, always at offset zero. */
    lui    $t5, PRIME_K0
    lw     $t5, PRIME($t5)
    nop
    xor    $t5, $t5, $v1
    or     $v0, $v0, $t5
    .rept 3
    nop
    .endr
    mfc0   $t1, $9             /* de0, S0 */
    mfc0   $t5, $9             /* de4, S1 */
    mfc0   $t6, $9             /* de8, S2 */
    nop
    lw     $t2, REQUEST($a1)   /* df0 */
    xor    $t2, $t2, $a2
    or     $v0, $v0, $t2
    subu   $t6, $t6, $t1       /* dfc, S2 - S0 */
.if PAD
    nop
.endif
    mfc0   $t3, $9             /* e00 or e04, E0 */
    mfc0   $t4, $9             /* E1 */
    mfc0   $t2, $9             /* E2 */
.if !PAD
    nop
.endif

    /* The mask is sticky across both triples and all iterations.
     * SUBU performs modulo-2^32 differences. SRL tests all bits above bit 0. */
    xori   $t6, $t6, 1         /* e10, S2 - S0 must equal 1 */
    or     $t9, $t9, $t6
    subu   $t6, $t5, $t1       /* S1 - S0 must be 0 or 1 */
    addu   $t8, $t8, $t6       /* start tally H */
    srl    $t6, $t6, 1
    or     $t9, $t9, $t6
    subu   $t6, $t2, $t3       /* e28, E2 - E0 */
    xori   $t6, $t6, 1
    or     $t9, $t9, $t6
    subu   $t6, $t4, $t3       /* E1 - E0 */
    srl    $t6, $t6, 1
    or     $t9, $t9, $t6

    addu   $t1, $t1, $t5       /* e40, S0 + S1 */
    addu   $t3, $t3, $t4       /* E0 + E1 */
    subu   $t6, $t3, $t1
    addu   $t7, $t7, $t6       /* sum of paired intervals */
    lw     $t4, OTHER($a1)     /* e50, after both triples and checks */
    nop
    xor    $t4, $t4, $a3
    or     $v0, $v0, $t4
    nop                        /* e60, 44 words including branch delay */
    addiu  $t0, $t0, -1
    bne    $t0, $zero, 2b
    nop
    beq    $1, $zero, 3f
    nop
    ori    $t0, $zero, 2048
    beq    $zero, $zero, 1b
    ori    $1, $zero, 0
3:
    mfhi   $t2
    mflo   $t3
    bltz   $t3, finish          /* Invalid entry. Neither write executes. */
    lui    $t1, 0xa440
    lw     $t4, 0($t1)
    xori   $t5, $t2, TOGGLE
    xor    $t4, $t4, $t5
    sw     $t2, 0($t1)          /* Restore full saved CTRL before returning. */
    sync
    lw     $t5, 0($t1)
    andi   $t4, $t4, 0x30f
    xor    $t5, $t5, $t2
    andi   $t5, $t5, 0x30f
    sll    $t4, $t4, 16
    sll    $t5, $t5, 20
    or     $t3, $t3, $t4
    or     $t3, $t3, $t5
finish:
    or     $t8, $t8, $t3        /* Low 12 bits tally. High bits VI error fields. */
    sw     $t7, 0($a0)
    sw     $t8, 4($a0)
    sw     $t9, 8($a0)
    sw     $v0, 12($a0)
    jr     $ra
    nop
setup_vi:
    andi   $t3, $t2, 0x30f
    xori   $t3, $t3, 0x20e
    bne    $t3, $zero, enter
    lui    $t3, 0x8000
    xori   $t3, $t2, TOGGLE
    sw     $t3, 0($t1)          /* 0x320e remains active, 0x320c requests blank. */
    sync
    lw     $t4, 0($t1)
    nop
    xor    $t3, $t4, $t3
    andi   $t3, $t3, 0xf
    sll    $t3, $t3, 12
enter:
    mthi   $t2
    beq    $zero, $zero, 1b
    mtlo   $t3
