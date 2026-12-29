/* Window 20 k4, 0x80000e54..0x80000eac. Timing UNPINNED.
 * https://hack64.net/docs/VR43XX.pdf p.474. No LW adjacent to MTC0.
 * https://n64brew.dev/wiki/Reality_Display_Processor/Interface
 */
.set noreorder
.set noat
.set nomacro
.text
    lui    $t3, 0x8000
    cache  0x14, 0xe80($t3)
    cache  0x14, SECOND($t3)
.if PAIRED
    lui    $t9, 0xa410
.else
    nop
.endif
    addiu  $t0, $zero, -4
.if PAIRED
    lw     $t8, 16($t9)       /* e68 DPC_CLOCK start */
.else
    ori    $t1, $zero, 1
.endif
    mfc0   $t2, $9
1:
.if PAIRED
    ori    $t1, $zero, 1
.else
    nop
.endif
    mtc0   $t0, $9
    mfc0   $t3, $9
    mfc0   $t4, $9
    mfc0   $t5, $9
    mfc0   $t6, $9
    addiu  $t1, $t1, -1
    bne    $t1, $zero, 1b
    nop
.if EARLY
    mfc0   $t7, $9            /* e94 */
    nop
.else
    nop
    mfc0   $t7, $9            /* e98 */
.endif
    mtc0   $t2, $9            /* e9c restore */
.if PAIRED
    nop
    lw     $t6, 16($t9)       /* ea4 DPC_CLOCK end */
    nop
    subu   $t8, $t6, $t8
.else
    nop
    nop
    nop
    mfc0   $t8, $13
.endif
