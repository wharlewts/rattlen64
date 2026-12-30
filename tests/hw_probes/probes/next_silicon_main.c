/* Paired physical-N64-confirmed regression probe driver:
 * next_silicon (Preflight 4499, Case IDs 4400-4401, 4403-4413; 101 words).
 * All observations precede the first checkpoint.
 */
#include "../common/probe_common.h"

extern void probe_silicon(uint32_t out[101]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[101] = {
        /* 4499 (1): Preflight magic "SI01" */
        0x53493031u,

        /* 4400 (10): SC/SCD with LLBit==0 + LL+SC positive control */
        0x01010114u, 0x55667788u,
        0x01010114u, 0xAABBCCDDu,
        0x0001020Cu, 0xCAFEBABEu,
        0x00010104u, 0x13572468u,
        0x00010114u, 0x99887766u,

        /* 4401 (8): CPU branch-in-delay-slot exception EPC - base == 0x4 */
        0x01110020u, 0x00000004u,
        0x01110020u, 0x00000004u,
        0x01110030u, 0x00000004u,
        0x01110010u, 0x00000004u,

        /* 4403 (8): RSP branch-in-delay-slot (J+BEQ, J+JAL, J+JALR) */
        0x00000000u, 0x00003333u,
        0x00000002u, 0x000000BCu, 0x00000000u,
        0x00000002u, 0x00000140u, 0x00000000u,

        /* 4404 (4): RSP MTC0(0x12345678) -> MFC0 read-only c5, c6, c10, c13 */
        0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u,

        /* 4405 (6): RSP unallocated SPECIAL functs -> SRLV rd, rs, rs */
        0x043B2A19u, 0x043B2A19u, 0x043B2A19u,
        0x043B2A19u, 0x043B2A19u, 0x043B2A19u,

        /* 4406 (8): SI DMA RD64B at 0x1FC0_07C4 (PIF RAM) and 0x1FC0_07B0 (PIF ROM lockout) */
        0xAA000000u, 0xAA000001u, 0xAA00000Eu, 0x00000000u,
        0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u,

        /* 4407 (6): PI_RD_LEN (0, 1, 7 -> 0x13E0_0000) post-DMA DRAM/CART addr */
        0x00245108u, 0x13E00002u,
        0x00245108u, 0x13E00002u,
        0x00245108u, 0x13E00008u,

        /* 4408 (8): BC1F/T/FL/TL preserving FCSR.Cause */
        0x0101F07Cu, 0x0181F07Cu, 0x0101F07Cu, 0x0181F07Cu,
        0x0101F07Cu, 0x0181F07Cu, 0x0101F07Cu, 0x0181F07Cu,

        /* 4409 (12): Dual-cause O|I trap handler suppressing disabled sticky flags */
        0x01005200u, 0x01005080u,
        0x01005200u, 0x01005080u,
        0x01005200u, 0x01005080u,
        0x01005200u, 0x01005080u,
        0x01005200u, 0x01005080u,
        0x01005240u, 0x010050C0u,

        /* 4410 (12): SUB.S exp=10, FS=1 exact cancellation with EN=0/U/I */
        0x00800000u, 0x0100300Eu,
        0x00800000u, 0x01000102u,
        0x00800000u, 0x01000082u,
        0x80800000u, 0x0100300Fu,
        0x80800000u, 0x01000103u,
        0x80800000u, 0x01000083u,

        /* 4411 (4): Config ($16) 4-bit EP writable mask with BE=1, K0=3 */
        0x7006E463u, 0x7F06E46Bu, 0x7C06E463u, 0x7006E463u,

        /* 4412 (6): KX=0 bit-31=0 non-zero upper bits raising TLBL Refill */
        0x00010208u, 0x00249000u,
        0x00010208u, 0x00000000u,
        0x00010208u, 0x00000000u,

        /* 4413 (8): BLTZAL/BGEZALL/BLTZALL/BGEZAL $ra & LWL/LWR/LDL/LDR BadVAddr */
        0x00010008u, 0x00030008u, 0x00000008u, 0x00030008u,
        0x00400003u, 0x00400003u, 0x00400003u, 0x00400003u,
    };
    static const uint32_t cids[14] = {
        4499u, 4400u, 4401u, 4403u, 4404u, 4405u, 4406u,
        4407u, 4408u, 4409u, 4410u, 4411u, 4412u, 4413u,
    };
    static const uint32_t starts[15] = {
        0u, 1u, 11u, 19u, 27u, 31u, 37u, 45u, 51u, 59u, 71u, 83u, 87u, 93u, 101u,
    };

    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-SILICON-SILENT";
#else
    const char *label = "NEXT-SILICON";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);

    uint32_t out[101];
    for (uint32_t i = 0; i < 101u; ++i) {
        out[i] = 0xFFFFFFFFu;
    }
    probe_silicon(out);

    for (uint32_t g = 0; g < 14u; ++g) {
        for (uint32_t i = starts[g]; i < starts[g + 1u]; ++i) {
            if (n64p_record_expected(&rec, cids[g], i - starts[g],
                                     expected[i], out[i], 0xFFFFFFFFu, 0u, 0u)) {
                return;
            }
        }
        if (g == 7u) {
            n64p_checkpoint(&rec);
        }
    }
    n64p_finish(&rec);
}
