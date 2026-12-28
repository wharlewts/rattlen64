/* Four DPC_CLOCK reads. Placement, latency and relative phase UNPINNED.
 * https://n64brew.dev/wiki/Reality_Display_Processor/Interface
 * https://hack64.net/docs/VR43XX.pdf sections 6 and 7.
 */
.set noreorder
.set noat
.set nomacro
.text
    lui   $t4, 0xa410
    ori   $t1, $zero, ITERATIONS
    mfc0  $t2, $9
    .rept LEAD
    nop
    .endr
    lw    $t5, 16($t4)
    .rept SPACING - 1
    nop
    .endr
    lw    $t6, 16($t4)
.if ITERATIONS
1:
    nop
    addiu $t1, $t1, -1
    bne   $t1, $zero, 1b
    nop
.else
    .rept SPACING - 1
    nop
    .endr
.endif
    lw    $t8, 16($t4)
    .rept SPACING - 1
    nop
    .endr
    lw    $t7, 16($t4)
    .rept TAIL
    nop
    .endr
    subu  $t8, $t8, $t6
    subu  $t7, $t7, $t5
    mtc0  $zero, $11
    mtc0  $t2, $9
