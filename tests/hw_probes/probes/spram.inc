    /* Read-only reference before the resident kernel. See spram-plan.md.
     * https://n64brew.dev/wiki/Reality_Display_Processor/Interface
     * https://n64brew.dev/wiki/RDRAM_Interface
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
    lui   $k0, 0xa070
    lw    $k1, 0($k0)
    mfc0  $t1, $9
    nop
    lw    $t2, DP_OFFSET($v0)
    lw    $k1, 0($k0)
    mfc0  $t3, $9
    nop
    lw    $k1, 0($k0)
    lw    $t5, DP_OFFSET($v0)
    mfc0  $t6, $9
    lw    $t7, DP_OFFSET($v0)
    nop
    lw    $k1, 0($k0)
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
