/* Hot issue-rate controls for the masked Count experiment.
 * Timing UNPINNED. https://n64brew.dev/wiki/Video_Interface
 * https://n64brew.dev/wiki/Reality_Display_Processor/Interface
 * https://hack64.net/docs/VR43XX.pdf sections 6 and 7.
 */
.set noreorder
.set noat
.set nomacro
.text
    lui   $t3, 0xa440
    lui   $t4, 0xa410
    ori   $t1, $zero, ITERATIONS
    mfc0  $t2, $9
    lw    $t5, 16($t3)          /* VI_CURRENT before */
    lw    $t6, 16($t4)          /* DPC_CLOCK before */
    lui   $t0, 0x0800
1:
.if TARGET == 9
    mtc0  $t0, $9
.elseif TARGET == 11
    mtc0  $t0, $11
.else
    nop
.endif
    addiu $t1, $t1, -1
    bne   $t1, $zero, 1b
    nop
    lw    $t8, 16($t4)          /* DPC_CLOCK after */
    lw    $t7, 16($t3)          /* VI_CURRENT after */
    sll   $t5, $t5, 16
    subu  $t8, $t8, $t6
    or    $t7, $t7, $t5
    mtc0  $zero, $11
    mtc0  $t2, $9
    nop
