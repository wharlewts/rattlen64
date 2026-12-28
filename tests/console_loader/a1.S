#if defined(A3) || defined(A5)
#define A2
#endif
/* Step 2 only. SC64 register definitions and unlock sequence:
 * https://github.com/Polprzewodnikowy/SummerCart64/blob/main/docs/01_memory_map.md
 * PI serialization: https://n64brew.dev/wiki/Peripheral_Interface
 * Cache operations: https://n64brew.dev/wiki/VR4300
 */
.set noreorder
.set noat
.section .copyboot,"ax"
.globl probe_main, probe_exc_handler, probe_emux_detect
probe_main:
    lui $t0,0x80
    bne $a2,$t0,probe_exc_handler
    nop
    la $t0,_source
    lui $t1,0xa070
    la $t2,_length
1:  lw $t3,0($t0)
    addiu $t0,$t0,4
    sw $t3,0($t1)
    addiu $t2,$t2,-4
    bnez $t2,1b
    addiu $t1,$t1,4
    sync
    lui $sp,0x8080
    j _begin
    addiu $sp,$sp,-32
probe_emux_detect:
probe_exc_handler:
    b probe_exc_handler
    nop

/* s0 SC64, s1 descriptor, s2 scratch, s3 session, s4 last seq,
 * s5 baseline CRC, s6 RUN, s7 PI. All PI transfers are aligned words. */
.macro idle
1:  lw $t9,16($s7)
    andi $t9,$t9,3
    bnez $t9,1b
    nop
.endm
.macro put reg,addr
    idle
    sw \reg,\addr
.endm
.macro get reg,addr
    idle
    lw \reg,\addr
    nop
.endm
.macro check offset,value
    lw $t0,\offset($s2)
    li $t1,\value
    bne $t0,$t1,reject
    nop
.endm
.macro selfcrc
    lui $a0,0xa070
    la $a1,_length
    jal crc
    nop
.endm
.section .resident,"ax"
    lui $s0,0xbfff
    lui $s1,0xb200
    lui $s2,0x8071
    lui $s7,0xa460
    move $s4,$zero
    sw $a0,124($s2)
    sw $a1,128($s2)
    sw $a2,132($s2)
    selfcrc
    move $s5,$v0
    sw $v0,120($s2)
    put $zero,16($s0)
    li $t0,0x5f554e4c
    put $t0,16($s0)
    li $t0,0x4f434b5f
    put $t0,16($s0)
    get $t0,12($s0)
    li $t1,0x53437632
    bne $t0,$t1,stop
    nop
    lui $t0,0x1000
    put $t0,20($s0)
    /* Boot challenge at DESC+256: session, nonce hi, nonce lo. */
    get $s3,256($s1)
    beqz $s3,stop
    nop
    get $t0,260($s1)
    get $t1,264($s1)
    sw $s3,104($s2)
    sw $zero,108($s2)
    sw $t0,112($s2)
    sw $t1,116($s2)
    li $t0,1
    sw $t0,100($s2)
    li $t0,0x48454c31
    sw $t0,96($s2)
    jal publish
    addiu $a2,$s1,1024
    lui $t0,0x2000
    put $t0,24($s0)
poll:
    get $t0,0($s0)
    lui $t1,0x80
    and $t0,$t0,$t1
    beqz $t0,poll
    nop
    get $s6,24($s0)
    lui $t0,0x1000
    put $t0,20($s0)
    srl $t0,$s6,24
    li $t1,16
    bne $t0,$t1,poll
    nop
    sll $s6,$s6,8
    srl $s6,$s6,8
    move $t0,$s1
    move $t1,$s2
    addiu $t2,$s2,80
2:  get $t3,0($t0)
    sw $t3,0($t1)
    addiu $t1,$t1,4
    bne $t1,$t2,2b
    addiu $t0,$t0,4
    move $a0,$s2
    jal crc
    li $a1,76
    lw $t0,76($s2)
    nop
    bne $v0,$t0,reject
    nop
    check 0,0x4a4f4231
    check 4,1
    lw $t0,8($s2)
    lw $t1,12($s2)
    bne $t0,$s3,reject
    nop
    bne $t1,$s6,reject
    nop
    beqz $s6,reject
    nop
    beq $s6,$s4,repeat
    addiu $t0,$s4,1
    bne $s6,$t0,reject
    nop
#ifndef A2
    check 24,70
    check 28,0
#endif
    check 32,8
    check 40,0x80000400
    check 44,0
    check 48,0
    check 52,0
    check 56,0
    check 60,1
    check 64,46875000 /* UNPINNED, no watchdog in A1 */
#ifndef A2
    check 68,0
#endif
    check 72,0
    lui $t0,0xb201
    get $t1,0($t0)
    get $t2,4($t0)
    sw $t1,80($s2)
    sw $t2,84($s2)
#ifdef A2
    jal validate_fixture
    nop
#else
    check 80,0x03e00008
#endif
#ifndef A5
    check 84,0
#endif
    addiu $a0,$s2,80
    jal crc
    li $a1,8
    lw $t0,36($s2)
    nop
    bne $v0,$t0,reject
    nop
    li $t0,0x80000400
    lw $t1,80($s2)
#ifdef A5
    lw $t2,84($s2)
    nop
    sw $t2,4($t0)
#else
    sw $zero,4($t0)
#endif
    sw $t1,0($t0)
    cache 0x15,0($t0)
    sync
    cache 0x10,0($t0)
    li $a0,0xa0000400
    jal crc
    li $a1,8
    lw $t0,36($s2)
    nop
    bne $v0,$t0,reject
    nop
    lui $t0,0x2100
    or $t0,$t0,$s6
    put $t0,24($s0)
    move $s4,$s6
    li $t0,0x52554e31
    sw $t0,96($s2)
    .irp off,4,8,12,16,20
    lw $t0,\off($s2)
    nop
    sw $t0,96+\off($s2)
    .endr
    li $t0,35
    sw $t0,120($s2)
    sw $zero,124($s2)
    sw $zero,128($s2)
#ifdef A3
    lw $t0,24($s2)
    li $t1,88
    bne $t0,$t1,normal_run
    nop
    li $t0,0x484e4731 /* HNG1: running, case zero, CP0 Status */
    sw $t0,96($s2)
    li $t0,0x52554e4e
    sw $t0,120($s2)
    mfc0 $t0,$12
    nop
    sw $t0,128($s2)
    li $t1,0x34000000
    bne $t0,$t1,stop
    nop
normal_run:
#endif
    jal publish
    addiu $a2,$s1,2048
#ifdef A2
    jal install_vectors
    nop
    move $k0,$zero
#endif
#ifdef A5
    la $t8,marker
    lui $t0,0x2000
    or $t8,$t8,$t0 /* uncached resident word */
#endif
    jal 0x80000400
    nop
#ifdef A2
finish_job:
#endif
#ifdef A5
    sync
    selfcrc
    beq $v0,$s5,intact
    nop
    li $t0,0x42414431 /* BAD1, baseline, observed, marker */
    sw $t0,96($s2)
    sw $s5,120($s2)
    sw $v0,124($s2)
    lw $t0,0($t8)
    nop
    sw $t0,128($s2)
    jal publish
    addiu $a2,$s1,2048
    b stop
    nop
intact:
#endif
    li $t0,0x52455331
    sw $t0,96($s2)
    jal publish
    lui $a2,0xb250
    sw $v0,128($s2)
#ifndef A5
    selfcrc
    bne $v0,$s5,stop
    nop
#endif
    lw $t0,76($s2)
    li $t1,0x53544131
    sw $t0,124($s2)
    sw $t1,96($s2)
    jal publish
    addiu $a2,$s1,1024
repeat:
    lw $t0,76($s2)
    lw $t1,124($s2)
    nop
    bne $t0,$t1,reject
    nop
#ifdef A2
    lw $t0,120($s2)
    nop
    b respond
    sll $t0,$t0,24
#else
    b respond
    lui $t0,0x2300
#endif
reject:
    lui $t0,0x2200
respond:
    or $t0,$t0,$s6
    put $t0,24($s0)
    b poll
    nop
stop:
    b stop
    nop

/* Publish ten words, comparing each readback before advancing. */
publish:
#ifdef A2
    li $t7,40
publish_record:
#endif
    move $t8,$ra
    addiu $a0,$s2,96
    jal crc
#ifdef A2
    addiu $a1,$t7,-4
    addu $t0,$s2,$t7
    sw $v0,92($t0)
#else
    li $a1,36
    sw $v0,132($s2)
#endif
    put $zero,0($a2)
    get $t0,0($a2)
    bnez $t0,stop
    nop
    li $t0,4
3:  addu $t1,$s2,$t0
    lw $t2,96($t1)
    addu $t3,$a2,$t0
    put $t2,0($t3)
    get $t4,0($t3)
    bne $t2,$t4,stop
    nop
    beqz $t0,4f
    addiu $t0,$t0,4
#ifdef A2
    sltu $t1,$t0,$t7
#else
    sltiu $t1,$t0,40
#endif
    bnez $t1,3b
    nop
    b 3b
    move $t0,$zero
4:  jr $t8
    nop

/* CRC-32/ISO-HDLC, nonempty buffer. */
crc:
    li $v0,-1
    li $t3,0xedb88320
5:  lbu $t0,0($a0)
    li $t1,8
    xor $v0,$v0,$t0
6:  andi $t2,$v0,1
    subu $t2,$zero,$t2
    and $t2,$t2,$t3
    srl $v0,$v0,1
    xor $v0,$v0,$t2
    addiu $t1,$t1,-1
    bnez $t1,6b
    nop
    addiu $a1,$a1,-1
    bnez $a1,5b
    addiu $a0,$a0,1
    jr $ra
    nor $v0,$v0,$zero

#ifdef A2
#include "fault.S"
#endif

#ifdef A5
marker:
    .word 0x13579bdf
#endif
