/* Offline assembly fragment for the four NOPs at 0x8000176c.
 * Inputs SKIP = 0, 1, 2. The first remaining NOP is the delay slot.
 * The Cause snapshot at 0x8000177c and store at 0x80001788 stay fixed.
 * Timing UNPINNED. See NEC VR4300 manual ch. 5, BEQ.
 */
    .section .text.sp_skip, "ax"
    .set noreorder
    .set noat
    .set mips3
    beq $zero, $zero, .Lnext
    nop
    .rept SKIP
    nop
    .endr
.Lnext:
    .rept 2-SKIP
    nop
    .endr
