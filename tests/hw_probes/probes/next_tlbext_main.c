/* Paired functional probe driver: next_tlbext (Case IDs 4299, 4200-4209).
 * All observations precede the first checkpoint.
 */
#include "../common/probe_common.h"

extern void probe_tlbext(uint32_t out[111]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[111] = {
        /* 4299 (1): Preflight magic "TLB2" */
        0x544C4232u,

        /* 4200 (14): PageMask variable page sizes (4K..16M), even & odd */
        0x4B000001u, 0x4B000002u,
        0x16B00001u, 0x16B00002u,
        0x64B00001u, 0x64B00002u,
        0x25600001u, 0x25600002u,
        0x10000001u, 0x10000002u,
        0x40000001u, 0x40000002u,
        0x16000001u, 0x16000002u,

        /* 4201 (10): Global G = G0 & G1 and ASID matching / mismatch */
        0xA1100001u, 0x00000001u,
        0xA1100001u, 0x00000001u,
        0x01020008u, 0x80000000u,
        0x80000000u, 0x00000000u,
        0x80000000u, 0x00000000u,

        /* 4202 (12): Dirty D=0 store -> TLB Modified (ExcCode=1) ordinary & BD, then D=1 */
        0x00000001u, 0x00000001u, 0x00000004u, 0x00000001u,
        0x10020008u, 0x00080100u, 0x00080100u, 0x10020033u,
        0x55AA1234u,
        0x00010110u, 0x80000004u,
        0xDEADBEEFu,

        /* 4203 (10): TLB Invalid on Store (general) vs TLB Refill on Store (refill) */
        0x00000001u, 0x00000001u, 0x0000000Cu, 0x10030004u, 0x10030044u,
        0x00000001u, 0x00000002u, 0x0000000Cu, 0x10040004u, 0x10040044u,

        /* 4204 (12): TLBP hit/mask/miss and TLBR readback masking */
        0x00000005u, 0x00000005u, 0x80000000u,
        0x0001E000u, 0x123400AAu, 0x03FFFFFEu, 0x03FFFFFEu,
        0x00000005u, 0x00000000u, 0x123400AAu, 0x00009017u, 0x00009057u,

        /* 4205 (12): Register traps TAKEN (TEQ, TNE, TLT, TLTU(BD), TGE, TGEU(BD)) */
        0x00010110u, 0x00000034u,
        0x00010110u, 0x00000034u,
        0x00010110u, 0x00000034u,
        0x00010110u, 0x80000034u,
        0x00010110u, 0x00000034u,
        0x00010110u, 0x80000034u,

        /* 4206 (12): Register traps NOT TAKEN (6x 32b) + 64-bit trap tests (6x) */
        0x00000001u, 0x00000001u, 0x00000001u, 0x00000001u, 0x00000001u, 0x00000001u,
        0x00000001u, 0x00010034u, 0x00010034u, 0x00010034u, 0x00010034u, 0x00000001u,

        /* 4207 (12): Immediate traps TAKEN (TEQI, TNEI, TLTI, TLTIU(BD), TGEI, TGEIU(BD)) */
        0x00010110u, 0x00000034u,
        0x00010110u, 0x00000034u,
        0x00010110u, 0x00000034u,
        0x00010110u, 0x80000034u,
        0x00010110u, 0x00000034u,
        0x00010110u, 0x80000034u,

        /* 4208 (6): Immediate traps NOT TAKEN */
        0x00000001u, 0x00000001u, 0x00000001u, 0x00000001u, 0x00000001u, 0x00000001u,

        /* 4209 (10): Odd-vs-even V split, TLBWR Wired=31, clean teardown */
        0xE0E01111u, 0x00000001u, 0x00000001u, 0x00000008u,
        0x0000001Fu, 0x55315531u, 0x00009157u,
        0x80000000u, 0x00000000u, 0x00000000u,
    };
    static const uint32_t starts[12] = {
        0, 1, 15, 25, 37, 47, 59, 71, 83, 95, 101, 111
    };

    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-TLBEXT-SILENT";
#else
    const char *label = "NEXT-TLBEXT";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);

    uint32_t out[111];
    for (uint32_t i = 0; i < 111u; ++i) {
        out[i] = 0xFFFFFFFFu;
    }
    probe_tlbext(out);

    for (uint32_t g = 0; g < 11u; ++g) {
        uint32_t cid = g ? (4199u + g) : 4299u;
        for (uint32_t i = starts[g]; i < starts[g + 1u]; ++i) {
            if (n64p_record_expected(&rec, cid, i - starts[g],
                                     expected[i], out[i], 0xFFFFFFFFu, 0u, 0u)) {
                return;
            }
        }
        if (g == 5u) {
            n64p_checkpoint(&rec);
        }
    }
    n64p_finish(&rec);
}
