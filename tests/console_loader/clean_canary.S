/* https://n64brew.dev/wiki/VR4300
 * After clean state, FR=1 CU1=1. Transfer padding UNPINNED.
 * a0 uncached 20-byte output, v0 mismatch union. Re-clean before dispatch.
 */
.section .resident,"ax"
.set noreorder
.set noat
.set mips3
.globl loader_canary
loader_canary:
    li $t0,0x12345678
    li $t1,0xabcdef01
    multu $t0,$t1
    lui $t2,0x3fc0
    lui $t3,0xbf00
    mtc1 $t2,$f0
    mtc1 $t3,$f2
    nop
    nop
    add.s $f4,$f0,$f2
    mfhi $t0
    mflo $t1
    sw $t0,0($a0)
    sw $t1,4($a0)
    sync
    lbu $t2,5($a0)
    mfc1 $t3,$f4
    cfc1 $t4,$31
    sw $t2,8($a0)
    sw $t3,12($a0)
    sw $t4,16($a0)
    sync
    move $v0,$zero
    .irp expected,0x0c379aaa,0x55065e78,6,0x3f800000,0
    lw $t0,0($a0)
    li $t1,\expected
    xor $t0,$t0,$t1
    or $v0,$v0,$t0
    addiu $a0,$a0,4
    .endr
    jr $ra
    nop
