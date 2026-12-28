/* VR4300 exceptions, vectors and cache ops
 * https://n64brew.dev/wiki/VR4300
 * common/boot.S clears TLB and BEV. Each build accepts only its exact fixtures.
 */
validate_fixture:
#ifdef A5
    check 80,0x03e00008
    lw $t0,84($s2)
    nop
    beqz $t0,empty
    nop
    check 24,88
    check 28,0
    check 68,0
    check 84,0xaf000000 /* sw zero,0(t8) in jr delay slot */
    jr $ra
    nop
#else
    li $t0,0x03e00008
    beq $t1,$t0,empty
    nop
    check 24,88
#ifdef A3
    check 28,0
    check 68,0
hang_fixture:
    check 80,0x1000ffff /* beq zero,zero,-1 with checked nop delay slot */
    jr $ra
    nop
#else
    check 28,2
    lw $t0,68($s2)
    li $t1,4
    beq $t0,$t1,adel
    li $t1,10
    beq $t0,$t1,ri
    li $t1,2
    bne $t0,$t1,reject
    nop
    check 80,0x8c020000 /* lw v0,0(zero) */
    jr $ra
    nop
adel:
    check 80,0x8c020001 /* lw v0,1(zero) */
    jr $ra
    nop
ri:
    check 80,0x0000003d /* reserved SPECIAL */
    jr $ra
    nop
#endif
#endif
empty:
    check 24,70
    check 28,0
    check 68,0
    jr $ra
    nop

install_vectors:
    la $t0,trampoline
    lw $t1,0($t0)
    lui $t0,0x8000
    .irp off,0,128,256,384
    sw $t1,\off($t0)
    sw $zero,4+\off($t0)
    cache 0x15,\off($t0)
    sync
    cache 0x10,\off($t0)
    .endr
    jr $ra
    nop
trampoline:
    j capture_fault
    nop

/* k0 is explicitly zero on entry to every allowed leaf. Save k1 before
 * using it. No stack, PI or calls until the complete frame is in RAM. */
capture_fault:
    .set push
    .set mips3
    lui $k0,0x8071
    sd $zero,136+26*8($k0)
    .irp n,0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,27,28,29,30,31
    sd $\n,136+\n*8($k0)
    .endr
    mfhi $k1
    sd $k1,392($k0)
    mflo $k1
    sd $k1,400($k0)
    .macro save_cp n,offset
    mfc0 $k1,$\n
    nop
    sw $k1,\offset($k0)
    .endm
    save_cp 13,408
    save_cp 14,412
    save_cp 12,416
    save_cp 8,420
    cfc1 $k1,$31
    nop
    nop
    sw $k1,424($k0)
    lw $k1,412($k0)
    li $k0,0x80000400
    bne $k1,$k0,stop
    nop
    la $k1,recover
    mtc0 $k1,$14
    nop
    nop
    nop
    eret
    nop
    .set pop
recover:
    lui $sp,0x8080
    addiu $sp,$sp,-32
    /* All permitted stubs preserve s0..s7. */
    lw $t0,408($s2)
    li $t1,36
    srl $t0,$t0,2
    andi $t0,$t0,31
    sw $t1,120($s2)
    sw $t0,124($s2)
    sw $zero,132($s2)
    li $t0,0x45584331
    sw $t0,96($s2)
    li $t7,336
    jal publish_record
    addiu $a2,$s1,2112
    b finish_job
    nop
