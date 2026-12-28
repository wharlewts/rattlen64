/* A6 direct map, kernel, IE=0. Execute entirely through KSEG1.
 * https://n64brew.dev/wiki/VR4300 CP0 and primary caches.
 * Hazard padding UNPINNED. Leaf routines clobber t0..t3, v0.
 */
.section .resident,"ax"
.set noreorder
.set noat
.set mips3
.globl dirty_cp0, clean_cp0, inspect_cp0
dirty_cp0:
    lui $t0,0x1400
    mtc0 $t0,$12
    li $t0,0x300
    mtc0 $t0,$13
    li $t0,1
    mtc0 $t0,$11
    mtc0 $t0,$6
    /* Leave R/W enables off. */
    mtc0 $t0,$19
    li $t0,8
    mtc0 $t0,$18
    li $t0,0x6000
    mtc0 $t0,$5
    mtc0 $t0,$10
    mtc0 $t0,$28
    nop
    jr $ra
    nop

clean_cp0:
    lui $t0,0x3400
    mtc0 $t0,$12
    mtc0 $zero,$13
    mtc0 $zero,$11
    mtc0 $zero,$18
    mtc0 $zero,$19
    lui $t0,0x8000
    mtc0 $t0,$10
    mtc0 $zero,$5
    mtc0 $zero,$6
    mtc0 $zero,$28
    nop
    jr $ra
    nop

/* Preserve raw Cause, check pending interrupts only. */
inspect_cp0:
    move $v0,$zero
    .irp n,12,13,11,18,19,10,5,6,28
    mfc0 $t0,$\n
    nop
    sw $t0,0($a0)
    .if \n == 12
    lui $t1,0x3400
    xor $t0,$t0,$t1
    .elseif \n == 13
    andi $t0,$t0,0xff00
    .elseif \n == 10
    lui $t1,0x8000
    xor $t0,$t0,$t1
    .endif
    or $v0,$v0,$t0
    addiu $a0,$a0,4
    .endr
    jr $ra
    nop

.globl dirty_cache, clean_cache, inspect_cache
/* Reserve 80200000..80207fff for this control only. */
dirty_cache:
    lui $t0,0x8020
    addiu $t1,$t0,0x4000
    li $t2,512
1:  sw $t0,0($t0)
    cache 0x14,0($t1)
    addiu $t0,$t0,16
    addiu $t2,$t2,-1
    bne $t2,$zero,1b
    addiu $t1,$t1,32
    sync
    jr $ra
    nop

clean_cache:
    lui $t0,0x8000
    move $t1,$t0
    li $t2,512
    sync
2:  cache 1,0($t0)
    cache 0,0($t1)
    addiu $t0,$t0,16
    addiu $t2,$t2,-1
    bne $t2,$zero,2b
    addiu $t1,$t1,32
    sync
    jr $ra
    nop

/* Raw TagLo pairs D then I. Invalid lines can retain address bits. */
inspect_cache:
    lui $t0,0x8000
    move $t1,$t0
    li $t2,512
    move $v0,$zero
3:  cache 5,0($t0)
    nop
    nop
    nop
    mfc0 $t3,$28
    nop
    sw $t3,0($a0)
    or $v0,$v0,$t3
    cache 4,0($t1)
    nop
    nop
    nop
    mfc0 $t3,$28
    nop
    sw $t3,4($a0)
    or $v0,$v0,$t3
    addiu $a0,$a0,8
    addiu $t0,$t0,16
    addiu $t2,$t2,-1
    bne $t2,$zero,3b
    addiu $t1,$t1,32
    andi $v0,$v0,0xc0
    mtc0 $zero,$28
    nop
    jr $ra
    nop

/* A6 only. Call after initial clean_cache, before dirty_cache.
 * https://n64brew.dev/wiki/VR4300 KSEG1 bypasses primary caches.
 * Verify each pass separately so stale successful writes cannot qualify.
 */
.globl poison_writeback, inspect_writeback
poison_writeback:
    lui $t0,0xa020
    li $t1,512
4:  sw $zero,0($t0)
    addiu $t1,$t1,-1
    bne $t1,$zero,4b
    addiu $t0,$t0,16
    sync
    move $t2,$zero
    b 6f
    move $t3,$zero

inspect_writeback:
    lui $t2,0x8020
    li $t3,16
6:  lui $t0,0xa020
    li $t1,512
    move $v0,$zero
7:  lw $t4,0($t0)
    addiu $t0,$t0,16
    xor $t4,$t4,$t2
    or $v0,$v0,$t4
    addiu $t1,$t1,-1
    bne $t1,$zero,7b
    addu $t2,$t2,$t3
    jr $ra
    nop
