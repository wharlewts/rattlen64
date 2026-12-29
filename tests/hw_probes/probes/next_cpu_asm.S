/* Synthetic emulator tests. NEC VR4300 User's Manual U10504EJ7V0UM00.
 * See cpu.py for printed pages and oracle scope. No nonzero RFU writes.
 * Interrupts are masked by the common boot code. No TLB entries are changed.
 */
    .section .text.probe_asm, "ax"
    .set noreorder
    .set noat
    .set mips3
    .macro save reg
    sw      \reg, 0($a0)
    addiu   $a0, $a0, 4
    .endm
    .macro write0 rd, value
    lui     $t0, ((\value >> 16) & 0xffff)
    ori     $t0, $t0, (\value & 0xffff)
    mtc0    $t0, \rd
    nop
    nop
    nop
    .endm
    .macro read0 rd
    mfc0    $t1, \rd
    nop
    save    $t1
    .endm
    .macro roundtrip rd, value
    write0  \rd, \value
    read0   \rd
    .endm
    .macro masked rd, mask
    mfc0    $t1, \rd
    nop
    andi    $t1, $t1, \mask
    save    $t1
    .endm

    .balign 16
    .globl probe_cpu
    .globl probe_cpu_end
probe_cpu:
    lui     $t0, 0x4350
    ori     $t0, $t0, 0x5531
    save    $t0
    /* 1140: Wired=31 leaves just one legal Random value (§§5.4.2, 5.4.4). */
    roundtrip $6, 31
    read0   $1
    read0   $1
    roundtrip $6, 0

    /* 1141: bit 5 is readable even though TLB operations ignore it. */
    .irp value, 0,31,32,63
    roundtrip $0, \value
    .endr
    write0  $0, 0

    /* 1142: ascending legal PageMask encodings, Table 5-7. */
    .irp value, 0,0x6000,0x1e000,0x7e000,0x1fe000,0x7fe000,0x1ffe000
    roundtrip $5, \value
    .endr
    write0  $5, 0

    /* 1143 and 1144: diagnostic byte, TagLo and TagHi. */
    .irp value, 0,0x55,0xaa,0xff
    roundtrip $26, \value
    .endr
    write0  $26, 0
    roundtrip $28, 0x0abcdec0
    roundtrip $28, 0
    roundtrip $29, 0

    /* 1145: Compare is stable, with all 32 bits available. */
    .irp value, 0x55555555,0xaaaaaaaa,0xffffffff,0
    roundtrip $11, \value
    .endr

    /* 1146: cross Count wrap to Compare, then clear IP7 with another
     * Compare write. A bounded poll miss produces zero in row 1. */
    masked  $12, 0xff01
    write0  $9, 0xfffffc00
    write0  $11, 0x400
    ori     $t2, $zero, 4096
1:  mfc0    $t1, $13
    nop
    andi    $t1, $t1, 0x8000
    bne     $t1, $zero, 2f
    addiu   $t2, $t2, -1
    bne     $t2, $zero, 1b
    nop
2:  save    $t1
    read0   $11
    write0  $11, 0x70001234
    masked  $13, 0x8000

    /* 1147: LL and SC on the same aligned cached word. */
    lui     $t0, 0x8024
    ori     $t0, $t0, 0x6800
    lui     $t1, 0x89ab
    ori     $t1, $t1, 0xcdef
    sw      $t1, 12($t0)
    ll      $t2, 12($t0)
    nop
    addiu   $t3, $t2, 1
    sc      $t3, 12($t0)
    nop
    lw      $t4, 12($t0)
    save    $t2
    save    $t3
    save    $t4
    read0   $17

    /* 1148: carry across the word boundary into the high half. */
    lui     $t1, 0x1234
    ori     $t1, $t1, 0x5679
    dsll32  $t1, $t1, 0
    daddiu  $t1, $t1, -1
    sd      $t1, 24($t0)
    lld     $t2, 24($t0)
    nop
    daddiu  $t3, $t2, 1
    scd     $t3, 24($t0)
    nop
    ld      $t4, 24($t0)
    dsrl32  $t5, $t2, 0
    dsrl32  $t6, $t4, 0
    save    $t5
    save    $t2
    save    $t3
    save    $t6
    save    $t4
    read0   $17

    /* 1149: independence of the two software pending bits. */
    .irp value, 0x100,0x200,0x300,0
    write0  $13, \value
    masked  $13, 0x300
    .endr
    jr      $ra
    nop
probe_cpu_end:
