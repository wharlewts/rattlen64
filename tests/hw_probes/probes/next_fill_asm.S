/* Nintendo Online Manuals 5.2 header/rcp.htm lines 310-361, 419, 451.
 * n64man/gdp/gDPSetCycleType, gDPSetScissor, gDPSetFillColor,
 * gDPFillRectangle, gDPFullSync. See fill.py for the pixel oracle.
 * https://n64brew.dev/wiki/Reality_Display_Processor
 * https://n64brew.dev/wiki/MIPS_Interface
 * Use KSEG1 for all commands and pixels. No text/telemetry during DMA.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .balign 16
    .globl probe_fill
    .globl probe_fill_end

    /* A timeout stores its stage in word zero and returns immediately.
     * 4096 is a polling limit, not a clock prediction. */
    .macro wait_reg base, off, mask, want, stage
    ori   $t6, $zero, 4096
1:  lw    $t7, \off(\base)
    andi  $t7, $t7, \mask
    xori  $t8, $t7, \want
    beq   $t8, $zero, 2f
    addiu $t6, $t6, -1
    bne   $t6, $zero, 1b
    nop
    ori   $v0, $zero, \stage
    jr    $ra
    sw    $v0, 0($a0)
2:
    .endm

    .macro status index
    lw    $t7, 12($t0)
    andi  $t7, $t7, 7
    sw    $t7, (4*\index)($a0)
    .endm

    .macro write_dp bits
    ori   $t5, $zero, \bits
    sw    $t5, 12($t0)
    .endm

    .macro command index, word
    lui   $t5, ((\word)>>16)
    ori   $t5, $t5, ((\word)&0xffff)
    sw    $t5, (4*\index)($t3)
    .endm

    /* Select the source and write a harmless list to the other memory.
     * On a bad source select, SyncFull still runs but all guards survive. */
    .macro list xbus, wide
    .if \xbus
    lui   $t3, 0xa400
    lui   $t4, 0xa028
    .else
    lui   $t3, 0xa028
    lui   $t4, 0xa400
    .endif
    ori   $t3, $t3, 0x0800
    ori   $t4, $t4, 0x0800
    .irp i,0,1,2,3,4,5,6,7,8,9,10,11,13
    sw    $zero, (4*\i)($t4)
    .endr
    lui   $t5, 0xe900
    sw    $t5, 48($t4)

    command 0, 0xe7000000       /* PipeSync */
    sw    $zero, 4($t3)
    command 2, 0xef300000       /* Fill mode, no Z, no blending */
    sw    $zero, 12($t3)
    command 4, (0xff100007+(\wide<<19))
    command 5, 0x00282000       /* 8 pixels per row */
    .if \wide
    command 6, 0xed000004       /* [0,8) x [1,4) */
    command 7, 0x00020010
    .else
    command 6, 0xed010004       /* [4,8) x [1,3) */
    command 7, 0x0002000c
    .endif
    command 8, 0xf7000000
    .if \wide
    command 9, 0x12ab34ff
    command 10, 0xf600c008      /* (0,0) through (3,2) */
    .else
    command 9, 0xf80107c1
    command 10, 0xf601c00c      /* (0,0) through (7,3) */
    .endif
    sw    $zero, 44($t3)
    command 12, 0xe9000000       /* SyncFull */
    sw    $zero, 52($t3)
    .endm

    .macro trial xbus, wide, row, stage
    list  \xbus, \wide
    .set  n, 0
    .rept (16+16*\wide)
    ori   $t5, $zero, (0x6000+n)
    sw    $t5, (4*n)($t2)
    .set  n, n+1
    .endr
    sync
    wait_reg $t1, 8, 32, 0, \stage
    sw    $t7, (4*\row)($a0)
    write_dp (0x19+\xbus)        /* clear flush, freeze, select source */
    lui   $t5, 0x0028
    ori   $t5, $t5, 0x0800
    sw    $t5, 0($t0)
    ori   $t5, $t5, 56
    sw    $t5, 4($t0)
    status (\row+1)
    lw    $t7, 8($t1)
    andi  $t7, $t7, 32
    sw    $t7, (4*(\row+2))($a0)
    write_dp 4                  /* release the queued list */
    wait_reg $t1, 8, 32, 32, (\stage+1)
    sw    $t7, (4*(\row+3))($a0)
    status (\row+4)
    sw    $t9, 0($t1)
    wait_reg $t1, 8, 32, 0, (\stage+2)
    sw    $t7, (4*(\row+5))($a0)
    .set  n, 0
    .rept (16+16*\wide)
    lw    $t5, (4*n)($t2)
    sw    $t5, (4*(\row+6+n))($a0)
    .set  n, n+1
    .endr
    .endm

probe_fill:
    lui   $t0, 0xa410
    lui   $t1, 0xa430
    lui   $t2, 0xa028
    ori   $t2, $t2, 0x2000
    lui   $t3, 0xa404
    wait_reg $t3, 16, 13, 1, 1  /* SP halted and DMA idle */
    wait_reg $t0, 12, 0x770, 0, 2
    ori   $t9, $zero, 0x0800
    sw    $t9, 0($t1)
    trial 0, 0, 1, 3
    trial 0, 1, 23, 6
    trial 1, 0, 61, 9
    trial 1, 1, 83, 12
    write_dp 0x21               /* idle flush, select RDRAM */
    status 121
    write_dp 0x15               /* return to unfrozen, flush clear */
    status 122
    lui   $v0, 0x464c
    ori   $v0, $v0, 0x3031
    jr    $ra
    sw    $v0, 0($a0)
probe_fill_end:
