/* https://n64brew.dev/wiki/Reality_Signal_Processor/Vector_Unit
 * Separate IMEM images. Dirty requires 16 bytes of FF at DMEM 0x300.
 * Each image starts at PC zero with DMA idle. */
.section .resident,"ax"
.globl dirty_vector, clean_vector, inspect_vector, vector_end
dirty_vector:
.set i,0
.rept 32
    .word 0xc8002030 | (i << 16)  /* LQV */
.set i,i+1
.endr
    .word 0x4b000070             /* VRCP V1[0], V0[0] */
    .word 0x4b000072             /* VRCPH, leave double precision pending */
    .word 0x24010001             /* addiu r1,r0,1 */
    .word 0x48811000             /* MTC2 r1,V2[0] */
    .word 0x24010000
    .word 0x4b020047             /* VMUDH V1,V0,V2[0] */
    .word 0x4a00004c             /* VMADL V1,V0,V0 */
    .word 0xc8022030
    .word 0xc8012030
    .word 13
clean_vector:
.set i,0
.rept 32
    .word 0x4a00002c | (i << 6) /* VXOR Vi,V0,V0 */
.set i,i+1
.endr
    .word 0x48c00000             /* CTC2 zero,VCO */
    .word 0x48c00800
    .word 0x48c01000
    .word 0x4b000072
    .word 0x4b000070
    .word 0x4a000044             /* VMUDL V1,V0,V0 */
    .word 13
inspect_vector:
.set i,0
.rept 32
    .word 0xe8002000 | (i << 16) | i
.set i,i+1
.endr
    .word 0x4b00005d             /* VSAR high, middle, low */
    .word 0xe8012020
    .word 0x4b20005d
    .word 0xe8012021
    .word 0x4b40005d
    .word 0xe8012022
    .word 0x4b000072             /* previous divider high */
    .word 0xe8012023
    .word 0x4b000070             /* restore clean baseline when V0 clean */
    .word 0x4a000044
    .word 13
vector_end:
