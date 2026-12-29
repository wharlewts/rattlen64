/* Emulator regressions, no timing assumptions. VR4300 User's Manual,
 * MIPS III branches, load/store instructions and CACHE operations.
 * Scratch line 0x00245000 is outside the probe image, VI and stack.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_rg
    .globl probe_rg_end
probe_rg:
    lui     $t0, 0x5247
    ori     $t0, $t0, 0x3031
    sw      $t0, 0($a0)

    /* T21. Bit zero comes from the delay slot, bit one from fallthrough. */
    ori     $t1, $zero, 1
    or      $t0, $zero, $zero
    beq     $t1, $t1, 1f
    ori     $t0, $t0, 1
    ori     $t0, $t0, 2
1:  sw      $t0, 4($a0)
    or      $t0, $zero, $zero
    bne     $t1, $t1, 2f
    ori     $t0, $t0, 1
    ori     $t0, $t0, 2
2:  sw      $t0, 8($a0)
    or      $t0, $zero, $zero
    beql    $t1, $t1, 3f
    ori     $t0, $t0, 1
    ori     $t0, $t0, 2
3:  sw      $t0, 12($a0)
    or      $t0, $zero, $zero
    bnel    $t1, $t1, 4f
    ori     $t0, $t0, 1
    ori     $t0, $t0, 2
4:  sw      $t0, 16($a0)

    /* T22. Sign and zero extension followed by narrow writes. */
    lui     $t0, 0xA024
    ori     $t0, $t0, 0x5000
    lui     $t1, 0x89ab
    ori     $t1, $t1, 0xcdef
    sw      $t1, 0($t0)
    lb      $t2, 0($t0)
    lbu     $t3, 0($t0)
    lh      $t4, 0($t0)
    lhu     $t5, 0($t0)
    lw      $t6, 0($t0)
    ori     $t1, $zero, 0x1357
    sb      $t1, 1($t0)
    lw      $t7, 0($t0)
    sh      $t1, 2($t0)
    lw      $t8, 0($t0)
    sb      $t1, 0($t0)
    lw      $t9, 0($t0)
    sw      $t2, 20($a0)
    sw      $t3, 24($a0)
    sw      $t4, 28($a0)
    sw      $t5, 32($a0)
    sw      $t6, 36($a0)
    sw      $t7, 40($a0)
    sw      $t8, 44($a0)
    sw      $t9, 48($a0)

    /* T23. Hold all nine observations in registers until the last read.
     * $t0 bypasses the D-cache, $t1 hits or allocates the same PA. */
    lui     $t1, 0x8024
    ori     $t1, $t1, 0x5000
    cache   0x11, 0($t1)
    ori     $v1, $zero, 0x1111
    sw      $v1, 0($t0)
    lw      $t2, 0($t1)
    ori     $v1, $zero, 0x2222
    sw      $v1, 0($t0)
    lw      $t3, 0($t1)
    ori     $v1, $zero, 0x3333
    sw      $v1, 0($t1)
    lw      $t4, 0($t1)
    lw      $t5, 0($t0)
    cache   0x19, 0($t1)
    lw      $t6, 0($t0)
    ori     $v1, $zero, 0x4444
    sw      $v1, 0($t0)
    lw      $t7, 0($t1)
    cache   0x11, 0($t1)
    lw      $t8, 0($t1)
    ori     $v1, $zero, 0x5555
    sw      $v1, 4($t1)
    cache   0x15, 0($t1)
    lw      $t9, 4($t0)
    ori     $v1, $zero, 0x6666
    sw      $v1, 4($t0)
    lw      $v0, 4($t1)
    sw      $t2, 52($a0)
    sw      $t3, 56($a0)
    sw      $t4, 60($a0)
    sw      $t5, 64($a0)
    sw      $t6, 68($a0)
    sw      $t7, 72($a0)
    sw      $t8, 76($a0)
    sw      $t9, 80($a0)
    sw      $v0, 84($a0)
    jr      $ra
    nop
probe_rg_end:
