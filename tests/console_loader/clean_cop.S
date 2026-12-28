/* https://n64brew.dev/wiki/VR4300
 * IE=0, FR=1, CU1=1. CU2 temporary. Hazard padding UNPINNED.
 * No FP arithmetic. a0 is an aligned uncached receipt pointer.
 */
.section .resident,"ax"
.set noreorder
.set noat
.set mips3
.set fp=64
.globl dirty_cop, clean_cop, inspect_cop
.macro enable_cu2
    lui $t1,0x7400
    mtc0 $t1,$12
    nop
    nop
    nop
    nop
.endm
.macro restore_status
    lui $t1,0x3400
    mtc0 $t1,$12
    nop
    nop
    nop
    nop
.endm
dirty_cop:
    enable_cu2
    li $t0,-33
    .word 0x48a84800 /* dmtc2 t0,9 */
    li $t1,1
    ctc1 $t1,$31
    .irp n,0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
    addiu $t0,$t0,1
    dmtc1 $t0,$f\n
    .endr
    restore_status
    jr $ra
    nop

clean_cop:
    enable_cu2
    .word 0x48a04800 /* dmtc2 zero,9 */
    ctc1 $zero,$31
    nop
    nop
    .irp n,0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
    dmtc1 $zero,$f\n
    .endr
    restore_status
    jr $ra
    nop

inspect_cop:
    enable_cu2
    .word 0x48284800 /* dmfc2 t0,9 */
    nop
    nop
    sd $t0,256($a0)
    cfc1 $t1,$31
    nop
    nop
    sw $t1,264($a0)
    sw $zero,268($a0)
    .irp n,0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
    sdc1 $f\n,(8*\n)($a0)
    .endr
    sync
    restore_status
    move $v0,$zero
    addiu $t1,$a0,272
1:
    lw $t0,0($a0)
    addiu $a0,$a0,4
    bne $a0,$t1,1b
    or $v0,$v0,$t0
    jr $ra
    nop
