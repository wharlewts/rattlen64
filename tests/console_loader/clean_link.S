/* https://n64brew.dev/wiki/VR4300
 * Kernel, IE=ERL=EXL=0, no interrupts. Hazard padding UNPINNED.
 * a1 = exclusive cached scratch word, a0 = uncached receipt.
 * Keep a1 and t0 live from dirty_link through inspect_link.
 */
.section .resident,"ax"
.set noreorder
.set noat
.set mips3
.globl dirty_link, clean_link, inspect_link
dirty_link:
    li $t0,0x1234
    sw $t0,0($a1)
    sync
    ll $t0,0($a1)
    jr $ra
    nop

/* Also usable standalone immediately before payload entry. Clobbers EPC. */
clean_link:
    lui $t1,0x3400
    ori $t1,$t1,2
    mtc0 $ra,$14
    mtc0 $t1,$12
    nop
    nop
    nop
    nop
    eret
    nop

inspect_link:
    li $t1,0x5678
    sc $t1,0($a1)
    sync
    lw $t2,0($a1)
    sw $t0,0($a0)
    sw $t1,4($a0)
    sw $t2,8($a0)
    xori $v0,$t0,0x1234
    xori $t2,$t2,0x1234
    or $v0,$v0,$t1
    or $v0,$v0,$t2
    jr $ra
    addiu $a0,$a0,12
