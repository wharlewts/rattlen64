/* Timing UNPINNED. Reference https://n64brew.dev/wiki/COP1 */
#include "operation.h"
.section .text.probe_asm,"ax"
.set noreorder
.set noat
.globl run_operation
.globl operation_site
.ent run_operation
run_operation:
    ctc1 $a2,$31
    nop
    nop
    ldc1 $f0,0($a0)
#if MULTIPLY
    ldc1 $f2,8($a0)
#else
    lwc1 $f4,8($a0)
#endif
    nop
    nop
operation_site:
#if MULTIPLY
    mul.d $f4,$f0,$f2
#else
    OPERATION $f4,$f0
#endif
    nop
    nop
#if MULTIPLY
    sdc1 $f4,0($a1)
#else
    swc1 $f4,0($a1)
#endif
    cfc1 $t0,$31
    nop
    nop
    sw $t0,8($a1)
    ctc1 $zero,$31
    nop
    nop
    jr $ra
    nop
.end run_operation
