/* Private model experiment only. The warm 2925 visit takes a two-bit
 * parameter after the cartridge challenge. Preserve the warm-up and loop.
 * All jr destinations share the line already fetched by jr. */
    .balign 32
    .globl vi_delay_gate
vi_delay_gate:
    andi    $k0, $ra, 0xffff
    xori    $k0, $k0, 0x08e8
    bne     $k0, $zero, .Lclear
    nop
    lui     $k0, 0xa400
    lw      $k0, 8($k0)
    nop
    srl     $k0, $k0, 8
    andi    $k0, $k0, 0xff
    xori    $k0, $k0, 1
    bne     $k0, $zero, .Lclear
    nop
    lui     $k1, 0xb3f0
    lw      $k1, 0xfc8($k1)
    nop
    andi    $k1, $k1, 3
    sll     $k1, $k1, 2
    lui     $k0, %hi(.Lexit_delay)
    addiu   $k0, $k0, %lo(.Lexit_delay)
    subu    $k0, $k0, $k1
    .balign 32
    jr      $k0
    or      $k0, $zero, $zero
    nop
    nop
    nop
.Lexit_delay:
    beq     $zero, $zero, .Lclear
    or      $k1, $zero, $zero
