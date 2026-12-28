/* https://n64brew.dev/wiki/Reality_Signal_Processor
 * v0 nonzero vetoes dispatch. Unsafe inspection returns without a receipt.
 */
.set noreorder
.set noat
.section .resident,"ax"
.globl dirty_sp, clean_sp, inspect_sp
dirty_sp:
    b .Lhalt
    addiu $t4, $zero, -1
clean_sp:
    b .Lhalt
    or $t4, $zero, $zero
inspect_sp:
    b .Linspect
    lui $t0, 0xa404
.Lhalt:
    lui $t0, 0xa404
    ori $t1, $zero, 2
    sw $t1, 16($t0)
    sync
    lui $t1, 1                /* 65536 polls UNPINNED */
    ori $t3, $zero, 1
.Lwait:
    lw $t2, 16($t0)
    addiu $t1, $t1, -1
    andi $t2, $t2, 0x1d      /* HALT, DMA_BUSY, DMA_FULL, IO_FULL */
    beq $t2, $t3, .Lready
    nop
    bnez $t1, .Lwait
    nop
.Lunsafe:
    jr $ra
    ori $v0, $zero, 1
.Lready:
    lui $t2, 0xa408
    bnez $t4, .Ldirty
    nop
    lui $t1, 0xaa
    ori $t1, $t1, 0xaaae     /* halt, clear signals and controls */
    sw $zero, 0($t2)
    sw $zero, 28($t0)        /* release semaphore, reads would acquire */
    b .Lfill
    nop
.Ldirty:
    ori $t1, $zero, 0x400    /* set SIG0 */
    ori $t3, $zero, 0xffc
    sw $t3, 0($t2)
.Lfill:
    sw $t1, 16($t0)
    lui $t1, 0xa400
    ori $t2, $t1, 0x2000
.Lstore:
    sw $t4, 0($t1)
    addiu $t1, $t1, 4
    bne $t1, $t2, .Lstore
    nop
    sync
    jr $ra
    or $v0, $zero, $zero
.Linspect:
    lw $t1, 16($t0)
    ori $t3, $zero, 1
    andi $t2, $t1, 0x1d
    bne $t2, $t3, .Lunsafe
    lui $t0, 0xa408
    lw $t2, 0($t0)
    sw $t1, 0($a0)
    sw $t2, 4($a0)
    andi $v0, $t1, 0xfffe
    andi $t2, $t2, 0xffc
    or $v0, $v0, $t2
    lui $t1, 0xa400
    ori $t2, $t1, 0x1000
    ori $t5, $t1, 0x2000
.Lbank:
    or $t4, $zero, $zero
.Lread:
    lw $t3, 0($t1)
    addiu $t1, $t1, 4
    bne $t1, $t2, .Lread
    or $t4, $t4, $t3
    sw $t4, 8($a0)
    addiu $a0, $a0, 4
    or $v0, $v0, $t4
    bne $t1, $t5, .Lbank
    addiu $t2, $t2, 0x1000
    jr $ra
    addiu $a0, $a0, 8
