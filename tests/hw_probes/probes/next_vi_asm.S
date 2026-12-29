/* Emulator-only VI readback, bank selection and cache visibility controls.
 * https://ultra64.ca/files/documentation/online-manuals/man/header/rcp.htm
 * No timing or displayed-pixel assertions. Silent has no scanout timing setup.
 * Scratch PA 0x240000 and 0x340010 use distinct cache indices and banks.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_vi
    .globl probe_vi_end
    .macro read_vi offset
    lw      $t1, 0($t0)
    lw      $t2, 4($t0)
    lw      $t3, 8($t0)
    sw      $t1, \offset($a0)
    sw      $t2, \offset+4($a0)
    sw      $t3, \offset+8($a0)
    .endm
    .macro read_aliases offset
    lw      $t1, 0($a1)
    lw      $t2, 16($a2)
    lw      $t3, 0($t8)
    lw      $t4, 16($t9)
    sw      $t1, \offset($a0)
    sw      $t2, \offset+4($a0)
    sw      $t3, \offset+8($a0)
    sw      $t4, \offset+12($a0)
    .endm
probe_vi:
    lui     $t0, 0x5649
    ori     $t0, $t0, 0x3031
    sw      $t0, 0($a0)
    lui     $t0, 0xa440
    lw      $t5, 0($t0)
    lw      $t6, 4($t0)
    lw      $t7, 8($t0)
    lui     $a1, 0xa024
    lui     $a2, 0xa034
    lui     $t8, 0x8024
    lui     $t9, 0x8034
    cache   0x11, 0($t8)
    cache   0x11, 16($t9)
    sync
    ori     $t1, $zero, 0x1357
    ori     $t2, $zero, 0x2468
    sw      $t1, 0($a1)
    sw      $t2, 16($a2)
    sync

    /* 1040..1042. Blank then 16-bit with origin A. */
    ori     $t1, $zero, 0x320c
    lui     $t2, 0x0024
    ori     $t3, $zero, 320
    sw      $t1, 0($t0)
    sw      $t2, 4($t0)
    sw      $t3, 8($t0)
    sync
    read_vi 4
    ori     $t1, $zero, 0x320e
    sw      $t1, 0($t0)
    sync
    read_vi 16
    read_aliases 28

    /* 1043. Reverse which uncached access shares the VI origin bank. */
    lui     $t1, 0x0034
    ori     $t1, $t1, 16
    sw      $t1, 4($t0)
    sync
    lw      $t1, 4($t0)
    lw      $t2, 0($a1)
    lw      $t3, 16($a2)
    sw      $t1, 44($a0)
    sw      $t2, 48($a0)
    sw      $t3, 52($a0)

    /* 1044..1046. Back to blank. Cached aliases retain the old values
     * until both lines have been explicitly invalidated. */
    ori     $t1, $zero, 0x320c
    lui     $t2, 0x0024
    sw      $t1, 0($t0)
    sw      $t2, 4($t0)
    sync
    read_vi 56
    ori     $t1, $zero, 0x369a
    ori     $t2, $zero, 0x48cd
    sw      $t1, 0($a1)
    sw      $t2, 16($a2)
    sync
    read_aliases 68
    cache   0x11, 0($t8)
    cache   0x11, 16($t9)
    sync
    lw      $t1, 0($t8)
    lw      $t2, 16($t9)
    sw      $t1, 84($a0)
    sw      $t2, 88($a0)

    /* 1047. Restore origin and width before restoring CTRL. */
    sw      $t6, 4($t0)
    sw      $t7, 8($t0)
    sw      $t5, 0($t0)
    sync
    lw      $t1, 0($t0)
    lw      $t2, 4($t0)
    lw      $t3, 8($t0)
    xor     $t1, $t1, $t5
    xor     $t2, $t2, $t6
    xor     $t3, $t3, $t7
    sw      $t1, 92($a0)
    sw      $t2, 96($a0)
    sw      $t3, 100($a0)

    /* 1048..1049. Idle DP status commands. No DMA or rendering. */
    lui     $t0, 0xa410
    ori     $t1, $zero, 8
    sw      $t1, 12($t0)
    sync
    lw      $t2, 12($t0)
    ori     $t1, $zero, 4
    sw      $t1, 12($t0)
    sync
    lw      $t3, 12($t0)
    andi    $t2, $t2, 2
    andi    $t3, $t3, 2
    sw      $t2, 104($a0)
    sw      $t3, 108($a0)
    jr      $ra
    nop
probe_vi_end:
