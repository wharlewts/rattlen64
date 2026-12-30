/* Paired Wave-2 physical-N64-confirmed regression probe driver:
 * next_silicon2 (Preflight 4599, Case IDs 4500-4511; 72 words).
 * All observations precede the first checkpoint.
 */
#include "../common/probe_common.h"

extern void probe_silicon2(uint32_t out[72]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[72] = {
        /* 4599 (1) [tiebreak2 4599]: Preflight magic "SI02" */
        0x53493032u,

        /* 4500 (4) [tiebreak2 4500]: RSP BREAK with IOB=1 when BROKE=0 and BROKE=1 */
        0x00000043u, 0x00000001u, 0x00000043u, 0x00000001u,

        /* 4501 (6) [tiebreak2 4501]: RSP SINGLE_STEP across taken J 0x040 & JALR 0x040 */
        0x00000004u, 0x00000040u, 0x00001111u, 0x0000600Du,
        0x00000040u, 0x000C0044u,

        /* 4502 (4) [tiebreak2 4503]: TLB large PageMask (16KB/64KB) unaligned low PFN reads */
        0xAA000000u, 0xAA001111u, 0xBB005555u, 0xBB001111u,

        /* 4503 (5) [tiebreak2 4504]: TLB OOB Index=0x25 & Wired=33,48 TLBWR->TLBP miss */
        0x00000025u, 0x10500055u, 0x00010021u, 0x00000001u, 0x00000001u,

        /* 4504 (6) [tiebreak2 4505]: Invalid COP0 sub-ops (rs=3, 7, RFE) in User/Sup CU0=0 */
        0x0001010Bu, 0x0001010Bu, 0x0001010Bu,
        0x0001010Bu, 0x0001010Bu, 0x0001010Bu,

        /* 4505 (8) [tiebreak2 4506]: Uncached SWL/SWR/SDL/SDR to SP DMEM 0xA400_0840 */
        0x44556677u, 0xA4A5A6A7u, 0x88000000u, 0xA4A5A6A7u,
        0x00112233u, 0x44556677u, 0x44556677u, 0x88000000u,

        /* 4506 (4) [tiebreak2 4507]: Cart ROM 0xB000_0000 LL->SC/SC/LL->SCD/SCD rt updates */
        0x00000001u, 0x00000000u, 0x00000001u, 0x00000000u,

        /* 4507 (6) [tiebreak2 4508]: DPC_STATUS CLR+SET (0x03, 0x0C, 0x30) masked & 0x07 */
        0x00000000u, 0x00000000u, 0x00000000u,
        0x00000001u, 0x00000002u, 0x00000004u,

        /* 4508 (8) [tiebreak2 4509]: PI_RD_LEN unaligned PI_DRAM_ADDR & 2 KiB row crossing */
        0x00220108u, 0x13E00146u, 0x00220108u, 0x13E00184u,
        0x002207F8u, 0x13E01002u, 0x00220808u, 0x13E0104Au,

        /* 4509 (4) [tiebreak2 4510]: AI_STATUS (& 0xC3100001) & VI_CTRL bit-16 / 0x0001FFFC */
        0x01100000u, 0x03100000u, 0x00010000u, 0x0001FFFCu,

        /* 4510 (6) [tiebreak2 4512]: MI_MODE repeat count & 0x0180/0x0600/0x3000 NO-OP */
        0x000000AAu, 0x00000000u, 0x000000AAu,
        0x00000000u, 0x00000100u, 0x00000200u,

        /* 4511 (10) [tiebreak2 4513]: Unaligned CACHE, ERL=1 KUSEG, K0=2, User CACHE/DMFC0 */
        0x00010104u, 0x11110001u, 0x00010104u, 0x11110002u,
        0x00000000u, 0xCAFE1234u, 0xBB000002u, 0xCC000002u,
        0x0001010Bu, 0x0001010Au,
    };
    static const uint32_t starts[14] = {
        0u, 1u, 5u, 11u, 15u, 20u, 26u, 34u, 38u, 44u, 52u, 56u, 62u, 72u,
    };

    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-SILICON2-SILENT";
#else
    const char *label = "NEXT-SILICON2";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);

    uint32_t out[72];
    for (uint32_t i = 0; i < 72u; ++i) {
        out[i] = 0xFFFFFFFFu;
    }
    probe_silicon2(out);

    for (uint32_t g = 0; g < 13u; ++g) {
        uint32_t cid = g ? (4499u + g) : 4599u;
        for (uint32_t i = starts[g]; i < starts[g + 1u]; ++i) {
            if (n64p_record_expected(&rec, cid, i - starts[g],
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
