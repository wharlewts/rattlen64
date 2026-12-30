/* Paired Wave-3 silicon tie-breaker probe driver: next_tiebreak3 (Case IDs 4699, 4600-4603).
 * All observations precede the first checkpoint.
 * Guest expectations match fixed Wave-2 rattlen64 baseline; observe mode records all
 * 45 words cleanly without fail-fast for physical N64 & 4-emulator comparison.
 */
#include "../common/probe_common.h"

extern void probe_tiebreak3(uint32_t out[45]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[45] = {
        /* 4699 (1): Preflight magic "TB03" */
        0x54423033u,

        /* 4600 (16): RSP SINGLE_STEP + BROKE + MTC0 c4 (SP_STATUS) dissection */
        0x00000001u, 0x00000021u, 0x00210004u, 0x00210008u,
        0x00610004u, 0x00000000u, 0x00610008u, 0x00000000u,
        0x00210004u, 0x00010008u, 0x00030014u, 0x00005555u,
        0x0021000Cu, 0x00000000u, 0x00010008u, 0x00000000u,

        /* 4601 (8): VR4300i LL -> MFC0 LLAddr hazard sweep & LL -> SC */
        0x00024000u, 0x00024001u, 0x00024002u, 0x00024003u,
        0x00024004u, 0x00000001u, 0x00000001u, 0x00000001u,

        /* 4602 (12): VR4300i OOB TLBR (Index = 32..63) CAM investigation */
        0x80000000u, 0x80002000u, 0x8000A000u, 0x00000000u,
        0x8001E000u, 0x8003E000u,
        0x10500055u, 0x00006000u, 0x00009156u, 0x00000000u,
        0x80000000u, 0x2AA000AAu,

        /* 4603 (8): AI_STATUS bit 19 (WC) & DACRATE/DMA state dissection */
        0x01100000u, 0x03100000u, 0x03100000u, 0x43100000u,
        0xC3100001u, 0x03100000u, 0x01100000u, 0x00000000u,
    };
    static const uint32_t starts[6] = {
        0, 1, 17, 25, 37, 45
    };

    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-TIEBREAK3-SILENT";
#else
    const char *label = "NEXT-TIEBREAK3";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);

    uint32_t out[45];
    for (uint32_t i = 0; i < 45u; ++i) {
        out[i] = 0xFFFFFFFFu;
    }
    probe_tiebreak3(out);

    for (uint32_t g = 0; g < 5u; ++g) {
        uint32_t cid = g ? (4599u + g) : 4699u;
        for (uint32_t i = starts[g]; i < starts[g + 1u]; ++i) {
            if (n64p_record_expected(&rec, cid, i - starts[g],
                                     expected[i], out[i], 0xFFFFFFFFu, 0u, 0u)) {
                return;
            }
        }
        if (g == 2u) {
            n64p_checkpoint(&rec);
        }
    }
    n64p_finish(&rec);
}
