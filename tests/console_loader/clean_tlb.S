/* A6. Kernel direct map only, interrupts disabled. No stack.
 * https://n64brew.dev/wiki/VR4300 (CP0, paired 4 KiB pages).
 * Hazard padding UNPINNED. Poison entries remain invalid.
 */
.section .resident,"ax"
.set noreorder
.set noat
.set mips3
.globl dirty_tlb, clean_tlb, inspect_tlb
dirty_tlb:
    b fill_tlb
    lui $t0,0x4000
clean_tlb:
    lui $t0,0x2000
fill_tlb:
    mtc0 $zero,$5
    mtc0 $zero,$2
    mtc0 $zero,$3
    move $t1,$zero
    li $t2,32
1:  mtc0 $t1,$0
    mtc0 $t0,$10
    nop
    nop
    nop
    tlbwi
    nop
    nop
    nop
    addiu $t1,$t1,1
    bne $t1,$t2,1b
    addiu $t0,$t0,8192
    jr $ra
    nop

/* a0 = 512-byte receipt. v0 = OR of all low-word differences.
 * Capture before restoring scratch CP0 registers. No early exit. */
inspect_tlb:
    lui $t0,0x2000
    move $t1,$zero
    li $t2,32
    move $v0,$zero
2:  mtc0 $t1,$0
    nop
    nop
    nop
    tlbr
    nop
    nop
    nop
    mfc0 $t3,$10
    mfc0 $t4,$5
    mfc0 $t5,$2
    mfc0 $t6,$3
    sw $t3,0($a0)
    sw $t4,4($a0)
    sw $t5,8($a0)
    sw $t6,12($a0)
    xor $t3,$t3,$t0
    .irp reg,t3,t4,t5,t6
    or $v0,$v0,$\reg
    .endr
    addiu $a0,$a0,16
    addiu $t1,$t1,1
    bne $t1,$t2,2b
    addiu $t0,$t0,8192
    lui $t0,0x8000
    mtc0 $t0,$10
    mtc0 $zero,$5
    mtc0 $zero,$2
    mtc0 $zero,$3
    mtc0 $zero,$0
    nop
    jr $ra
    nop
