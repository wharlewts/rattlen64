/* A6 after D writeback/invalidation. KSEG1 https://n64brew.dev/wiki/VR4300
 * a1 = declared bytes from payload base. a0 = trusted uncached receipt.
 * v0 = -1 invalid extent, 0 successful fill, OR of errors for inspection.
 * Leaf, clobbers t0..t6. */
.section .resident,"ax"
.set noreorder
.set noat
.set mips3
.globl dirty_ram, clean_ram, inspect_ram
dirty_ram:
    b 1f
     addiu $t6,$zero,-1
clean_ram:
    b 1f
     or $t6,$zero,$zero
inspect_ram:
    addiu $t6,$zero,1
1:
    addiu $v0,$zero,-1
    addiu $t0,$a1,-1
    lui $t1,0x003f
    ori $t1,$t1,0xfc00
    sltu $t0,$t0,$t1
    beq $t0,$zero,5f
     andi $t0,$a1,3
    bne $t0,$zero,5f
     lui $t0,0xa000
    ori $t0,$t0,0x0400
    addu $t1,$t0,$a1
    or $v0,$zero,$zero
    addiu $t2,$zero,1
    beq $t6,$t2,3f
     nop
2:
    xor $t2,$t0,$t6
    sw $t2,0($t0)
    addiu $t0,$t0,4
    bne $t0,$t1,2b
     nop
    b 5f
     sync
3:
    lw $t2,0($t0)
    nop
    xor $t3,$t0,$t2
    or $v0,$v0,$t3
    addiu $t0,$t0,4
    bne $t0,$t1,3b
     nop
    sw $a1,0($a0)
    sw $t0,4($a0)
    sw $v0,8($a0)
    addiu $a0,$a0,12
    sync
5:
    jr $ra
     nop
