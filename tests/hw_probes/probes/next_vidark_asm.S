/* Early origin and CPU placements from next_vidark. Change mode only
 * for the bounded timed loop. Never poll for a line while blank.
 * https://n64.readthedocs.io/#video-interface
 * See docs/critical-vi.md for paired Count assumptions. UNPINNED.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_vidark
    .globl probe_vidark_end
    .globl vidark_loop

    .macro line bank
    lui     $t0, (0x8028+16*\bank)
    cache   0x11, 0x0c40($t0)
    cache   0x11, 0x2c40($t0)
    lui     $t0, (0xa028+16*\bank)
    sw      $a2, 0x0c40($t0)
    sw      $a3, 0x0c48($t0)
    ori     $t1, $zero, 0x369a
    sw      $t1, 0x2c40($t0)
    sw      $a3, 0x2c48($t0)
    .endm

    .macro visit cpu, screen, conflict, dark
    lui     $a1, (0x8028+16*\cpu)
    lui     $s5, (0x0020+16*\screen)
    .if \conflict
    ori     $v1, $zero, 0x369a
    .else
    ori     $v1, $zero, 0x1357
    .endif
    xori    $a0, $fp, (2*\dark)
    jal     .Lmeasure
    ori     $s4, $a1, (0x0c40+0x2000*\conflict)
    .endm

    .macro wait_line half, stage
    lui     $t0, 4
1:  lw      $t1, 16($s0)
    nop
    andi    $t1, $t1, 0x3fe
    xori    $t2, $t1, \half
    beq     $t2, $zero, 2f
    addiu   $t0, $t0, -1
    bne     $t0, $zero, 1b
    nop
    beq     $zero, $zero, .Lrestore
    ori     $v0, $zero, \stage
2:
    .endm

probe_vidark:
    addiu   $sp, $sp, -48
    sw      $ra, 0($sp)
    sw      $s0, 4($sp)
    sw      $s1, 8($sp)
    sw      $s2, 12($sp)
    sw      $s3, 16($sp)
    sw      $s4, 20($sp)
    sw      $s5, 24($sp)
    sw      $s6, 28($sp)
    sw      $s7, 32($sp)
    sw      $fp, 36($sp)
    or      $s7, $a0, $zero
    addiu   $s6, $s7, 32
    lui     $s0, 0xa440
    lw      $s1, 0($s0)
    lw      $s2, 4($s0)
    lw      $s3, 8($s0)
    lw      $t0, 24($s0)
    lw      $t1, 28($s0)
    lui     $t2, 0xa410
    lw      $t2, 12($t2)
    or      $fp, $s1, $zero
    andi    $s1, $s1, 0x30f
    andi    $s3, $s3, 0xfff
    andi    $t0, $t0, 0x3ff
    andi    $t1, $t1, 0xfff
    andi    $t2, $t2, 0x770
    sw      $s1, 4($s7)
    sw      $s2, 8($s7)
    sw      $s3, 12($s7)
    sw      $t2, 20($s7)
    sw      $t0, 24($s7)
    sw      $t1, 28($s7)
    xori    $t0, $t0, 525
    xori    $t1, $t1, 0xc15
    or      $t2, $t2, $t0
    or      $t2, $t2, $t1
    xori    $t0, $s1, 0x20e
    xori    $t1, $s3, 320
    or      $t2, $t2, $t0
    or      $t2, $t2, $t1
    lui     $t0, 0x0010
    xor     $t0, $s2, $t0
    or      $t2, $t2, $t0
    bne     $t2, $zero, .Lverify
    ori     $v0, $zero, 1

    /* Initialize and verify 256 KiB per source, including guard area
     * beyond the 320 x 240 x 2 visible bytes. All accesses uncached. */
    lui     $t0, (0xa020)
    lui     $t1, (0xa030)
    lui     $t2, 0x0843
    ori     $t2, $t2, 0x0843
    lui     $t3, 1
3:  sw      $t2, 0($t0)
    sw      $t2, 0($t1)
    addiu   $t0, $t0, 4
    addiu   $t3, $t3, -1
    bne     $t3, $zero, 3b
    addiu   $t1, $t1, 4
    sync
    lui     $t3, 1
    or      $t4, $zero, $zero
4:  addiu   $t0, $t0, -4
    addiu   $t1, $t1, -4
    lw      $t5, 0($t0)
    lw      $t6, 0($t1)
    xor     $t5, $t5, $t2
    xor     $t6, $t6, $t2
    or      $t4, $t4, $t5
    or      $t4, $t4, $t6
    addiu   $t3, $t3, -1
    bne     $t3, $zero, 4b
    nop
    sw      $t4, 16($s7)
    bne     $t4, $zero, .Lverify
    ori     $v0, $zero, 2
    ori     $a2, $zero, 0x1357
    ori     $a3, $zero, 0x2468
    line    0
    line    1
    sync

    /* CPU, screen, conflict, blank. Reverse cell order for CPU 3. */
    visit   0, 0, 0, 0
    visit   0, 0, 0, 1
    visit   0, 0, 1, 0
    visit   0, 0, 1, 1
    visit   0, 1, 1, 1
    visit   0, 1, 1, 0
    visit   0, 1, 0, 1
    visit   0, 1, 0, 0
    visit   1, 0, 0, 0
    visit   1, 0, 0, 1
    visit   1, 0, 1, 0
    visit   1, 0, 1, 1
    visit   1, 1, 1, 1
    visit   1, 1, 1, 0
    visit   1, 1, 0, 1
    visit   1, 1, 0, 0
    lui     $v0, 0x5644
    beq     $zero, $zero, .Lrestore
    ori     $v0, $v0, 0x4b31

.Lmeasure:
    wait_line 516, 3
    sw      $s5, 4($s0)
    sync
    lw      $t1, 4($s0)
    nop
    sw      $t1, 0($s6)
    wait_line 80, 4
    sw      $a0, 0($s0)
    sync
    lw      $t2, 0($s0)
    nop
    andi    $t2, $t2, 0x30f
    sll     $t2, $t2, 10
    or      $t1, $t1, $t2
    sw      $t1, 4($s6)
    ori     $t0, $zero, 32
    ori     $1, $zero, 1
    beq     $zero, $zero, .Lclear
    nop

    .balign 32
.Lclear:
    or      $t7, $zero, $zero
    or      $t8, $zero, $zero
    or      $t9, $zero, $zero
    or      $v0, $zero, $zero
    .rept 4
    nop
    .endr
vidark_loop:
    or      $t5, $s4, $zero
    lw      $t5, 0($t5)
    nop
    xor     $t5, $t5, $v1
    or      $v0, $v0, $t5
    .rept 3
    nop
    .endr
    mfc0    $t1, $9
    mfc0    $t5, $9
    mfc0    $t6, $9
    nop
    lw      $t2, 0xc40($a1)
    xor     $t2, $t2, $a2
    or      $v0, $v0, $t2
    subu    $t6, $t6, $t1
    mfc0    $t3, $9
    mfc0    $t4, $9
    mfc0    $t2, $9
    nop
    xori    $t6, $t6, 1
    or      $t9, $t9, $t6
    subu    $t6, $t5, $t1
    addu    $t8, $t8, $t6
    srl     $t6, $t6, 1
    or      $t9, $t9, $t6
    subu    $t6, $t2, $t3
    xori    $t6, $t6, 1
    or      $t9, $t9, $t6
    subu    $t6, $t4, $t3
    srl     $t6, $t6, 1
    or      $t9, $t9, $t6
    addu    $t1, $t1, $t5
    addu    $t3, $t3, $t4
    subu    $t6, $t3, $t1
    addu    $t7, $t7, $t6
    lw      $t4, 0xc48($a1)
    nop
    xor     $t4, $t4, $a3
    or      $v0, $v0, $t4
    nop
    addiu   $t0, $t0, -1
    bne     $t0, $zero, vidark_loop
    nop
    beq     $1, $zero, .Ldone
    nop
    ori     $t0, $zero, 2048
    beq     $zero, $zero, .Lclear
    ori     $1, $zero, 0
.Ldone:
    lw      $t0, 16($s0)
    lw      $t1, 0($s0)
    sw      $fp, 0($s0)
    sync
    lw      $t2, 0($s0)
    sw      $t7, 12($s6)
    andi    $t0, $t0, 0x3fe
    andi    $t1, $t1, 0x30f
    andi    $t2, $t2, 0x30f
    sll     $t1, $t1, 10
    sll     $t3, $t2, 20
    or      $t0, $t0, $t1
    or      $t0, $t0, $t3
    sw      $t0, 8($s6)
    sw      $t8, 16($s6)
    sw      $t9, 20($s6)
    sw      $v0, 24($s6)
    bne     $t2, $s1, .Lrestore
    ori     $v0, $zero, 5
    jr      $ra
    addiu   $s6, $s6, 28
.Lrestore:
    sw      $fp, 0($s0)
    sw      $s2, 4($s0)
    sync
.Lverify:
    lw      $t0, 0($s0)
    lw      $t1, 4($s0)
    lw      $t2, 8($s0)
    lui     $t3, 0xa410
    lw      $t3, 12($t3)
    andi    $t0, $t0, 0x30f
    andi    $t2, $t2, 0xfff
    andi    $t3, $t3, 0x770
    xor     $t0, $t0, $s1
    xor     $t1, $t1, $s2
    xor     $t2, $t2, $s3
    sw      $t0, 480($s7)
    sw      $t1, 484($s7)
    sw      $t2, 488($s7)
    sw      $t3, 492($s7)
    sw      $v0, 0($s7)
    lw      $ra, 0($sp)
    lw      $s0, 4($sp)
    lw      $s1, 8($sp)
    lw      $s2, 12($sp)
    lw      $s3, 16($sp)
    lw      $s4, 20($sp)
    lw      $s5, 24($sp)
    lw      $s6, 28($sp)
    lw      $s7, 32($sp)
    lw      $fp, 36($sp)
    jr      $ra
    addiu   $sp, $sp, 48

probe_vidark_end:
    nop
