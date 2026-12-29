/* VI line compare and MI.VI latch. Nintendo Online Manuals 5.2,
 * header/rcp.htm lines 448-451 and 520-544.
 * https://n64brew.dev/wiki/Video_Interface
 * https://n64brew.dev/wiki/MIPS_Interface
 * Non-interlaced NTSC only. No line-duration or IRQ-latency claim.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_line
    .globl probe_line_end

    /* 262144 reads maximum per stage. Retain the failing stage in v0.
     * VI_CURRENT bit 0 encodes the field, ignore it for position. */
    .macro wait base, off, mask, wanted, stage
    ori   $v0, $zero, \stage
    lui   $t6, 4
1:  lw    $t7, \off(\base)
    andi  $t7, $t7, \mask
    xori  $t8, $t7, \wanted
    beq   $t8, $zero, 2f
    addiu $t6, $t6, -1
    bne   $t6, $zero, 1b
    nop
    beq   $zero, $zero, .Lrestore
    nop
2:
    .endm

    .macro sample base, off, mask, slot
    lw    $t7, \off(\base)
    andi  $t7, $t7, \mask
    sw    $t7, (4*\slot)($a0)
    .endm

    .macro compare line, value, row, stage
    ori   $t7, $zero, \line
    sw    $t7, 12($t0)
    sample $t0, 12, 1023, \row
    sample $t1, 8, 8, (\row+1)
    wait  $t1, 8, 8, 8, \stage
    sw    $t7, (4*(\row+2))($a0)
    sample $t0, 16, 1022, (\row+3)
    /* Leave pending for two additional scanlines. Merely reading
     * VI_CURRENT or advancing the scan must not acknowledge MI.VI. */
    wait  $t0, 16, 1022, (\line+4), (\stage+1)
    sw    $t7, (4*(\row+4))($a0)
    sample $t1, 8, 8, (\row+5)
    ori   $t7, $zero, \value
    sw    $t7, 16($t0)
    wait  $t1, 8, 8, 0, (\stage+2)
    sw    $t7, (4*(\row+6))($a0)
    sample $t0, 16, 1022, (\row+7)
    .endm

    .macro restored offset, prior, slot
    lw    $t7, \offset($t0)
    xor   $t7, $t7, \prior
    sw    $t7, (4*\slot)($a0)
    .endm

probe_line:
    lui   $t0, 0xa440
    lui   $t1, 0xa430
    lw    $t2, 0($t0)
    lw    $t3, 12($t0)
    lw    $t4, 24($t0)
    lw    $t5, 28($t0)
    ori   $t9, $zero, 0
    beq   $t4, $zero, .Lblank
    andi  $t7, $t5, 0xfff
    bne   $t7, $zero, .Lstart
    nop
.Lblank:
    /* A silent emulator boot has zero VI timing. Only initialize
     * sync registers on an already blank VI. Never blank a live display. */
    andi  $t7, $t2, 3
    bne   $t7, $zero, .Lrestore
    ori   $v0, $zero, 1
    ori   $t9, $zero, 1
    ori   $t7, $zero, 0x0c15
    sw    $t7, 28($t0)
    ori   $t7, $zero, 525
    sw    $t7, 24($t0)
.Lstart:
    ori   $t7, $zero, 1022
    sw    $t7, 12($t0)
    sw    $zero, 16($t0)
    wait  $t1, 8, 8, 0, 2
    sample $t0, 12, 1023, 1
    wait  $t0, 16, 1022, 64, 3
    sample $t1, 8, 8, 2
    compare 80, 0, 3, 4
    compare 160, 1022, 11, 7
    lui   $v0, 0x4c4e
    ori   $v0, $v0, 0x3031
.Lrestore:
    beq   $t9, $zero, .Lrearm
    nop
    sw    $t4, 24($t0)
    sw    $t5, 28($t0)
.Lrearm:
    sw    $t3, 12($t0)
    sw    $zero, 16($t0)
    sync
    restored 0, $t2, 19
    restored 12, $t3, 20
    restored 24, $t4, 21
    restored 28, $t5, 22
    jr    $ra
    sw    $v0, 0($a0)
probe_line_end:
