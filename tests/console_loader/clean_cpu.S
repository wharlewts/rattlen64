/* A6 kernel, IE=0, CU1=FR=1. Clobbers every register except f1..f31.
 * https://n64brew.dev/wiki/VR4300 Hazard padding UNPINNED.
 * Separate entry points for the skipped and normal paths. Both save
 * the caller outside the receipt, then dirty even sp, k0 and ra.
 */
.section .resident,"ax"
.set noreorder
.set noat
.set mips3
.set fp=64
.globl skip_cpu, dirty_cpu, clean_cpu, inspect_cpu
.macro seed_cpu
    lui $k0,0xa072
    sd $ra,272($k0)
    .irp n,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
        addiu $\n,$zero,-\n
    .endr
    mthi $30
    mtlo $31
.endm
skip_cpu:
    seed_cpu
    b .Linspect_cpu
    nop
dirty_cpu:
    seed_cpu
clean_cpu:
    mthi $zero
    mtlo $zero
    .irp n,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
        or $\n,$zero,$zero
    .endr
inspect_cpu:
.Linspect_cpu:
    dmtc1 $k0,$f0
    lui $k0,0xa072
    .irp n,0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,27,28,29,30,31
        sd $\n,(8*\n)($k0)
    .endr
    dmfc1 $t0,$f0
    mfhi $t1
    mflo $t2
    sd $t0,208($k0)
    sd $t1,256($k0)
    sd $t2,264($k0)
    dmtc1 $zero,$f0
    sync
    or $v0,$zero,$zero
    addiu $t1,$k0,272
1:
    lw $t0,0($k0)
    addiu $k0,$k0,4
    bne $k0,$t1,1b
    or $v0,$v0,$t0
    ld $ra,0($k0)
    or $a0,$k0,$zero
    jr $ra
    nop
