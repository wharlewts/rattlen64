/* VR4300, https://hack64.net/docs/VR43XX.pdf p.420. UNPINNED timing.
 * DMTC0 to 32-bit Count is undefined. DOUBLE is software-only.
 */
.set noreorder
.set noat
.set nomacro
.text
    lui    $t2, 0x1234
    ori    $t2, $t2, 0x5678
    dsll32 $t2, $t2, 0
    ori    $t2, $t2, 0x2000
    addiu  $t0, $zero, -DISTANCE
    nop
    nop
    nop
    mtc0   $t0, $9
.irp slot,1,2,3,4,5,6,7,8,9,10,11,12,13
.if \slot == GAP
.if DOUBLE
    dmtc0  $t2, $9
.else
    mtc0   $t2, $9
.endif
.elseif \slot == ACK
    mtc0   $zero, $11
.elseif \slot == SAMPLE
.if EARLY
    mfc0   $t7, $13
.else
    mfc0   $t7, $9
.endif
.elseif BD && (\slot == GAP - 1)
    beq    $zero, $zero, 1f
.elseif BD && (\slot == GAP + 1)
    ori    $t7, $zero, 0x55
1:
.else
    nop
.endif
.endr
    mfc0   $t8, $13
