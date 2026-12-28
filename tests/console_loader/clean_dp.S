/* https://n64brew.dev/wiki/Reality_Display_Processor
 * Caller keeps SP halted. Never unfreeze a pending command stream.
 * a0 points to uncached receipt. v0 != 0 vetoes dispatch.
 */
.set noreorder
.set noat
.section .resident,"ax"
.globl dirty_dp, clean_dp, inspect_dp
dirty_dp:
    b .Lwait_dp
    ori $t3, $zero, 2         /* select XBUS without starting DMA */
clean_dp:
    b .Lwait_dp
    ori $t3, $zero, 0x3d5     /* clear XBUS, freeze, flush and counters */
inspect_dp:
    b .Lsample_dp
    lui $t0, 0xa410
.Lwait_dp:
    lui $t0, 0xa410
    lui $t1, 1                /* 65536 polls UNPINNED */
.Lpoll_dp:
    lw $t2, 12($t0)
    addiu $t1, $t1, -1
    andi $v0, $t2, 0x778     /* GCLK, busy, valid */
    beqz $v0, .Lset_dp
    nop
    bnez $t1, .Lpoll_dp
    nop
    jr $ra                    /* timeout, no write */
    nop
.Lset_dp:
    sw $t3, 12($t0)
    sync
    jr $ra
    nop
.Lsample_dp:
    lw $t2, 12($t0)
    nop
    sw $t2, 0($a0)
    andi $v0, $t2, 0x77f     /* archive CBUF_READY without requiring it */
    jr $ra
    addiu $a0, $a0, 4
