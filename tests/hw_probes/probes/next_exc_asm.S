/* NEC VR4300 User's Manual U10504EJ7V0UM00 ch.5/6, ERET and TLBWI.
 * https://n64brew.dev/wiki/MIPS_Interface
 * https://n64brew.dev/wiki/Reality_Signal_Processor/Interface
 * Firmware has IE/BEV/EXL/ERL and all MI masks clear, SP halted, no
 * TLB mappings. Save and restore the two patched vectors before telemetry.
 * All bounds count instructions. Interrupt latency is UNPINNED. */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_exc
    .globl probe_exc_end

    .macro publish off
    cache 0x19, \off($t2)
    sync
    cache 0x10, \off($t2)
    nop
    nop
    nop
    .endm

    .macro status bits
    lui   $t2, 0x3400
    ori   $t2, $t2, \bits
    mtc0  $t2, $12
    nop
    nop
    nop
    nop
    .endm

    .macro clear_sp
    ori   $t2, $zero, 0x555
    sw    $t2, 12($t0)
    ori   $t2, $zero, 8
    sw    $t2, 16($t1)
    lw    $t2, 8($t0)
    .rept 16
    nop
    .endr
    .endm

    /* v0 points to control words. a0 indexes the current 12-word record.
     * a1 is bounded recovery, [a2,a3] the permitted EPC interval. */
    .macro prepare id, lo, hi, recovery
    addiu $a0, $v0, (12 + (\id - 1201)*48)
    la    $a1, \recovery
    la    $a2, \lo
    la    $a3, \hi
    ori   $t3, $zero, 0x5abe
    .endm

    .macro finish
    mfc0  $t2, $12
    nop
    andi  $t2, $t2, 0x407
    sw    $t2, 28($a0)
    status 0
    lw    $t2, 8($t0)
    andi  $t2, $t2, 1
    sw    $t2, 32($a0)
    lw    $t2, 12($t0)
    sw    $t2, 36($a0)
    mfc0  $t2, $13
    nop
    andi  $t2, $t2, 0x400
    sw    $t2, 40($a0)
    sw    $t3, 44($a0)
    .endm

    .macro irq id, mask, bits
    clear_sp
    prepare \id, .Lbegin\@, .Lend\@, .Lrecover\@
    ori   $t2, $zero, \mask
    sw    $t2, 12($t0)
    ori   $t2, $zero, 16           /* SP_SET_INTR, IE still off */
    sw    $t2, 16($t1)
    lw    $t2, 8($t0)
    .rept 16
    nop
    .endr
    lui   $t2, 0x3400
    ori   $t2, $t2, \bits
    mtc0  $t2, $12
.Lbegin\@:
    .rept 128
    nop
    .endr
.Lend\@:
    nop
.Lrecover\@:
    finish
    .endm

    .macro fault id, delay, syscall
    prepare \id, .Lepc\@, .Lepc\@, .Lrecover\@
    lui   $t2, 0xa020
.Lepc\@:
    .if \delay
    beq   $zero, $zero, .Lrecover\@
    .endif
    .if \syscall
    syscall
    .else
    lw    $t3, 2($t2)              /* AdEL must preserve destination */
    .endif
.Lrecover\@:
    finish
    .endm

    .macro tlb id
    prepare \id, .Lepc\@, .Lepc\@, .Lrecover\@
    lui   $t2, 0x0040              /* VA 00400000 -> PA 00200000 */
.Lepc\@:
    lw    $t3, 0($t2)
.Lrecover\@:
    finish
    .endm

probe_exc:
    or    $v0, $a0, $zero
    mfc0  $v1, $12
    lui   $t0, 0xa430
    lui   $t1, 0xa404
    lui   $t2, 0x4558
    ori   $t2, $t2, 0x3031
    sw    $t2, 0($v0)
    la    $t3, .Ltrampoline
    lw    $t8, 0($t3)
    lui   $t2, 0x8000
    lw    $t4, 0($t2)
    lw    $t5, 4($t2)
    lw    $t6, 0x180($t2)
    lw    $t7, 0x184($t2)
    sw    $t8, 0($t2)
    lw    $t9, 4($t3)
    sw    $t9, 4($t2)
    sw    $t8, 0x180($t2)
    lw    $t9, 8($t3)
    sw    $t9, 0x184($t2)
    publish 0
    publish 0x180

    irq   1201, 2, 0x401
    irq   1202, 1, 0x401          /* MI.SP masked */
    irq   1203, 2, 0x001          /* IM2 disabled */
    irq   1204, 2, 0x400          /* IE disabled */
    clear_sp
    fault 1205, 0, 0
    fault 1206, 1, 0
    fault 1207, 0, 1
    fault 1208, 1, 1

    /* Boot invalidated every TLB entry, PageMask=0, ASID=0. Stage
     * EntryLo0 for a single refill handler TLBWI into slot zero. */
    lui   $t2, 0xa020
    ori   $t3, $zero, 0xcafe
    sw    $t3, 0($t2)
    sync
    mtc0  $zero, $0
    ori   $t2, $zero, 0x8016
    mtc0  $t2, $2
    tlb   1209
    lui   $t2, 0x0040
    mtc0  $t2, $10
    ori   $t2, $zero, 0x8014       /* Matching VPN2 but V=0 */
    mtc0  $t2, $2
    nop
    nop
    nop
    nop
    tlbwi
    nop
    nop
    nop
    nop
    tlb   1210
    lui   $t2, 0x8000
    mtc0  $t2, $10
    mtc0  $zero, $2
    nop
    nop
    nop
    nop
    tlbwi
    nop
    nop
    nop
    nop
    ori   $t3, $zero, 31
    mtc0  $t3, $0
    sw    $t4, 0($t2)
    sw    $t5, 4($t2)
    sw    $t6, 0x180($t2)
    sw    $t7, 0x184($t2)
    publish 0
    publish 0x180
    lui   $t2, 0xa000
    lw    $t3, 0($t2)
    xor   $t4, $t4, $t3
    lw    $t3, 4($t2)
    xor   $t5, $t5, $t3
    lw    $t3, 0x180($t2)
    xor   $t6, $t6, $t3
    lw    $t3, 0x184($t2)
    xor   $t7, $t7, $t3
    or    $t4, $t4, $t5
    or    $t6, $t6, $t7
    or    $t4, $t4, $t6
    sw    $t4, 4($v0)
    mfc0  $t2, $12
    nop
    xor   $t2, $t2, $v1
    sw    $t2, 8($v0)
    jr    $ra
    nop

.Ltrampoline:
    j     .Lhandler
    ori   $k0, $zero, 2            /* refill at 80000000 */
    ori   $k0, $zero, 1            /* general at 80000180 */

.Lhandler:
    lw    $k1, 0($a0)
    addiu $k1, $k1, 1
    sw    $k1, 0($a0)
    addiu $k1, $k1, -1
    bne   $k1, $zero, .Lduplicate
    nop
    sw    $k0, 4($a0)
    mfc0  $k1, $13
    lui   $k0, 0x8000
    ori   $k0, $k0, 0x047c
    and   $k1, $k1, $k0
    sw    $k1, 8($a0)
    mfc0  $k0, $12
    nop
    andi  $k0, $k0, 0x407
    sw    $k0, 12($a0)
    mfc0  $k0, $14
    nop
    sltu  $k1, $k0, $a2
    sltu  $k0, $a3, $k0
    or    $k1, $k1, $k0
    xori  $k1, $k1, 1
    sw    $k1, 16($a0)
    lw    $k0, 8($t0)
    andi  $k0, $k0, 1
    sw    $k0, 24($a0)
    lw    $k0, 8($a0)
    andi  $k0, $k0, 0x7c
    beq   $k0, $zero, .Lack
    nop
    ori   $k1, $zero, 0x20
    beq   $k0, $k1, .Lredirect     /* SYSCALL has no BadVAddr */
    nop
    mfc0  $k0, $8
    nop
    sw    $k0, 20($a0)
    lw    $k0, 4($a0)
    ori   $k1, $zero, 2
    bne   $k0, $k1, .Lredirect
    nop
    /* Refill: retry the same load exactly once. */
    tlbwi
    nop
    nop
    nop
    nop
    eret
    nop
.Lack:
    ori   $k0, $zero, 8
    sw    $k0, 16($t1)
    lw    $k0, 8($t0)
    .rept 16
    nop
    .endr
    eret
    nop
.Lduplicate:
    /* Bound an unexpected retry or reentry and preserve first evidence. */
    lui   $k0, 0x3400
    ori   $k0, $k0, 2
    mtc0  $k0, $12
    nop
    nop
    nop
    nop
.Lredirect:
    mtc0  $a1, $14
    nop
    nop
    nop
    nop
    eret
    nop
probe_exc_end:
