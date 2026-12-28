/* A6, IE off, SP halted, DP idle, no cart access until verified.
 * https://n64brew.dev/wiki/MIPS_Interface
 * https://n64brew.dev/wiki/Peripheral_Interface
 * https://n64brew.dev/wiki/Serial_Interface
 * https://n64brew.dev/wiki/Audio_Interface
 * https://n64brew.dev/wiki/Video_Interface
 */
.set noreorder
.set noat
.section .resident,"ax"
.globl dirty_io, clean_io, inspect_io
.macro bases
    lui $t0, 0xa430
    lui $t1, 0xa460
    lui $t2, 0xa480
    lui $t3, 0xa450
    lui $t4, 0xa440
.endm
dirty_io:
    b .Lstart
    ori $v1, $zero, 1
clean_io:
    b .Lstart
    or $v1, $zero, $zero
inspect_io:
    b .Linspect
    or $v0, $zero, $zero
.Lstart:
    bases
    lui $t5, 1              /* 65536 polls UNPINNED */
    lui $t9, 0xc000
.Lwait:
    lw $t6, 16($t1)
    lw $t7, 24($t2)
    lw $t8, 12($t3)
    or $t6, $t6, $t7
    andi $t6, $t6, 3
    and $t8, $t8, $t9
    or $v0, $t8, $t6
    beqz $v0, .Lidle
    addiu $t5, $t5, -1
    bnez $t5, .Lwait
    nop
    jr $ra
    nop
.Lidle:
    beqz $v1, .Lclean
    nop
    ori $t5, $zero, 0xaaa
    sw $t5, 12($t0)
    ori $t5, $zero, 0x41
    sw $t5, 20($t1)
    sw $t5, 36($t1)
    sw $t5, 12($t4)
    sync
    jr $ra
    nop
.Lclean:
    ori $t5, $zero, 0x555
    sw $t5, 12($t0)
    ori $t5, $zero, 0x800
    sw $t5, 0($t0)         /* DP IRQ */
    ori $t5, $zero, 2
    sw $t5, 16($t1)
    sw $zero, 24($t2)
    sw $zero, 8($t3)
    sw $zero, 12($t3)
    sw $zero, 0($t4)
    ori $t5, $zero, 1023
    sw $t5, 12($t4)
    sw $zero, 16($t4)
    /* DOM1 header 80371240 as in common/ipl3_stub.S */
    ori $t5, $zero, 0x40
    sw $t5, 20($t1)
    ori $t5, $zero, 0x12
    sw $t5, 24($t1)
    ori $t5, $zero, 7
    sw $t5, 28($t1)
    ori $t5, $zero, 3
    sw $t5, 32($t1)
    /* DOM2 unused, fixed conservative settings UNPINNED */
    sw $t5, 48($t1)
    ori $t5, $zero, 15
    sw $t5, 44($t1)
    ori $t5, $zero, 255
    sw $t5, 36($t1)
    sw $t5, 40($t1)
    sync
    jr $ra
    nop

.macro sample base, offset, mask, target
    lw $t5, \offset(\base)
    ori $t6, $zero, \target
    sw $t5, 0($a0)
    andi $t5, $t5, \mask
    xor $t5, $t5, $t6
    or $v0, $v0, $t5
    addiu $a0, $a0, 4
.endm
.Linspect:
    bases
    sample $t0, 12, 63, 0
    sample $t1, 16, 15, 0
    sample $t2, 24, 0x100b, 0
    lw $t5, 12($t3)
    lui $t6, 0xc000
    sw $t5, 0($a0)
    and $t5, $t5, $t6
    or $v0, $v0, $t5
    addiu $a0, $a0, 4
    sample $t4, 0, 3, 0
    sample $t4, 12, 1023, 1023
    sample $t1, 20, 255, 64
    sample $t1, 24, 255, 18
    sample $t1, 28, 15, 7
    sample $t1, 32, 3, 3
    sample $t1, 36, 255, 255
    sample $t1, 40, 255, 255
    sample $t1, 44, 15, 15
    sample $t1, 48, 3, 3
    sample $t0, 8, 63, 0
    jr $ra
    nop
