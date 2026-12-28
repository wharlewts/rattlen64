/* https://n64brew.dev/wiki/Reality_Signal_Processor
 * a1 trusted resident image, a2 byte length. a0 uncached receipt cursor.
 * Require clean_sp before first launch. No dispatch on nonzero v0. */
.set noreorder
.set noat
.section .resident,"ax"
.globl launch_vector
launch_vector:
    addiu $v0,$zero,1
    lui $t0,0xa404
    lw $t1,16($t0)
    andi $t1,$t1,0xfffd       /* HALT, optional BROKE */
    bne $t1,$v0,.Lreturn
    addiu $t2,$zero,156
    beq $a2,$t2,.Lseed
    addiu $t2,$zero,168
    beq $a2,$t2,.Lseed
    addiu $t2,$zero,172
    bne $a2,$t2,.Lreturn
    nop
.Lseed:
    lui $t1,0xa400
    addiu $t2,$t1,784
    addiu $t3,$zero,-1
.Lfill:
    sw $t3,0($t1)
    addiu $t1,$t1,4
    bne $t1,$t2,.Lfill
    nop
    sync
    lui $t1,0xa400
.Lcheck:
    lw $t4,0($t1)
    bne $t4,$t3,.Lreturn
    addiu $t1,$t1,4
    bne $t1,$t2,.Lcheck
    nop
    addu $t2,$a1,$a2
    or $t3,$a1,$zero
    lui $t1,0xa400
.Lcopy:
    lw $t4,0($t3)
    sw $t4,4096($t1)
    addiu $t3,$t3,4
    bne $t3,$t2,.Lcopy
    addiu $t1,$t1,4
    sync
    lui $t1,0xa400
.Lverify:
    lw $t4,0($a1)
    lw $t5,4096($t1)
    bne $t4,$t5,.Lreturn
    addiu $a1,$a1,4
    bne $a1,$t2,.Lverify
    addiu $t1,$t1,4
    lui $t1,0xa408
    sw $zero,0($t1)
    sync
    lw $t2,0($t1)
    bne $t2,$zero,.Lreturn
    ori $t2,$zero,5           /* CLR_HALT | CLR_BROKE */
    sw $t2,16($t0)
    sync
    lui $t2,1                 /* 65536 polls UNPINNED */
    ori $t3,$zero,3
.Lwait:
    lw $t4,16($t0)
    andi $t4,$t4,65535
    beq $t4,$t3,.Ldone
    addiu $t2,$t2,-1
    bne $t2,$zero,.Lwait
    nop
    b .Lreturn
    nop
.Ldone:
    lw $t2,0($t1)
    bne $t2,$a2,.Lreturn     /* BREAK advances PC, check on silicon */
    addiu $t2,$zero,172
    bne $a2,$t2,.Lok
    lui $t1,0xa400
    addiu $t2,$t1,576
    addiu $t4,$t1,560
    or $t5,$zero,$zero
.Lsave:
    lw $t3,0($t1)
    sw $t3,0($a0)
    sync
    lw $t6,0($a0)
    bne $t6,$t3,.Lreturn
    lui $t7,0x7fff
    bne $t1,$t4,.Lfold
    nop
    xor $t3,$t3,$t7
.Lfold:
    or $t5,$t5,$t3
    addiu $t1,$t1,4
    bne $t1,$t2,.Lsave
    addiu $a0,$a0,4
    bne $t5,$zero,.Lreturn
    addiu $v0,$zero,2
.Lok:
    or $v0,$zero,$zero
.Lreturn:
    jr $ra
    nop
