    /* Caller saved its return address in t9 and loaded a1 in the delay slot.
     * Only the three load offsets change. DPC_STATUS and DPC_CLOCK are
     * read-only here. https://n64brew.dev/wiki/Reality_Display_Processor/Interface
     * NEC VR4300 manual chapter 5 (CACHE Fill). Timing UNPINNED.
     */
    .org probe_spref + 0x670, 0
.Lreference:
    lui   $v0, 0xa410
    ori   $v1, $a1, 0x0d20
    cache 0x14, 0($v1)
    cache 0x14, 32($v1)
    cache 0x14, 64($v1)
    sync
    nop
    nop
    mfc0  $t1, $9
    lw    $t2, DP_OFFSET($v0)
    nop
    nop
    mfc0  $t3, $9
    lw    $t5, DP_OFFSET($v0)
    nop
    nop
    nop
    mfc0  $t6, $9
    lw    $t7, DP_OFFSET($v0)
    nop
    nop
    mfc0  $t8, $9
    sw    $t1, 484($a0)
    sw    $t2, 488($a0)
    sw    $t3, 492($a0)
    sw    $t5, 496($a0)
    sw    $t6, 500($a0)
    sw    $t7, 504($a0)
    sw    $t8, 508($a0)
    jr    $ra
    ori   $a1, $a1, 0x1740
