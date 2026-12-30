/* Paired Wave-3 RDP + SI silicon tie-breaker probe driver: next_tiebreak5 (4899, 4800-4808).
 * All 93 observations execute inside pinned `probe_tiebreak5` before any N64P recording
 * or checkpointing (0 observer drift between normal and silent builds).
 * Guest expectations match current rattlen64 baseline; observe mode records all
 * 93 words cleanly without fail-fast for physical N64 & 4-emulator comparison.
 */
#include "../common/probe_common.h"

extern void probe_tiebreak5(uint32_t out[93]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[93] = {
        /* 4899 ( 1): Preflight magic "TB05" */
        0x54423035u,

        /* 4800 (10): Lead #1 — CYCLE_FILL SetScissor XL inclusivity & subpixel XH/YH/YL */
        0x00C411EEu, 0x11223344u, 0x00012222u, 0x11223344u, 0x00620977u,
        0x11223344u, 0x00681077u, 0x11223344u, 0x9D983C31u, 0xF8013344u,

        /* 4801 (10): Lead #2 — OP_TRI_UNSHADED AA=1 subpixel SetScissor XH/YH rounding */
        0x7C7C7C00u, 0x007C7C7Cu, 0x7C7C7C00u, 0x007C7C7Cu, 0x7E7E0000u,
        0x00000000u, 0x7C7C7C00u, 0x00000000u, 0x7C7C7C00u, 0x007C7C7Cu,

        /* 4802 (10): Lead #3 — 1-cycle FillRect subpixel coord truncation */
        0x00242277u, 0x00FF00E0u, 0x00242277u, 0x00000000u, 0x00242277u,
        0x112233E0u, 0x0001FFFFu, 0xCC8844E0u, 0x70CB6FA5u, 0x0012113Bu,

        /* 4803 (10): Lead #4 — CYCLE_2 / 16bpp COPY / 1CYC_PRIM FillRect fallback */
        0x00312288u, 0xFF0000FFu, 0x001C1144u, 0xF80107C1u, 0x00312288u,
        0xFF0000FFu, 0x001C1144u, 0xF80107C1u, 0x001C1144u, 0xF80107C1u,

        /* 4804 ( 8): Lead #5 — SetPrimDepth packed Z-buffer dz=0x0FFF boundary */
        0x1A281A28u, 0x1A281A28u, 0x1A2A1A2Au, 0x1A2A1A2Au,
        0x1A2A1A2Au, 0x1A2A1A2Au, 0x1A2B1A2Bu, 0xCAA2CAA2u,

        /* 4805 ( 8): Lead #6 — 16bpp CYCLE_FILL halfword parity on +0/+2/+4/+6 FB addr */
        0x3BF382F7u, 0xDEADBEEFu, 0xDCF35E13u, 0xBEEFDEADu,
        0x255AB21Fu, 0xDEADBEEFu, 0xC2DAB2F3u, 0xBEEFDEADu,

        /* 4806 (12): Lead #7 — RGB_DITHER (MAGIC_SQ / BAYER / NONE) in 1-cycle FillRect */
        0x4DD759C5u, 0x848484E0u, 0x164803C5u, 0x13273BE0u, 0x164803C5u, 0x13273BE0u,
        0x164803C5u, 0x13273BE0u, 0xF4337AC5u, 0xF735F735u, 0xF4337AC5u, 0xF735F735u,

        /* 4807 ( 8): Sanity check — Settled README.md triangle color-layout (CVG_ZAP) */
        0xFFFF00E0u, 0x00FF00E0u, 0x000000E0u, 0xFF0000E0u,
        0x0000FFE0u, 0x112233E0u, 0x3E3E3E00u, 0xFFC1FFC1u,

        /* 4808 (16): SI_DRAM_ADDR post-DMA advance across +0..+7 (WR64B & RD64B) */
        0x00260008u, 0x00260008u, 0x00260008u, 0x00260008u,
        0x0026000Cu, 0x0026000Cu, 0x0026000Cu, 0x0026000Cu,
        0x00260208u, 0x00260208u, 0x00260208u, 0x00260208u,
        0x0026020Cu, 0x0026020Cu, 0x0026020Cu, 0x0026020Cu,
    };
    static const uint32_t starts[11] = {
        0, 1, 11, 21, 31, 41, 49, 57, 69, 77, 93
    };

    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-TIEBREAK5-SILENT";
#else
    const char *label = "NEXT-TIEBREAK5";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);

    uint32_t out[93];
    for (uint32_t i = 0; i < 93u; ++i) {
        out[i] = 0xFFFFFFFFu;
    }
    probe_tiebreak5(out);

    for (uint32_t g = 0; g < 10u; ++g) {
        uint32_t cid = g ? (4799u + g) : 4899u;
        for (uint32_t i = starts[g]; i < starts[g + 1u]; ++i) {
            if (n64p_record_expected(&rec, cid, i - starts[g],
                                     expected[i], out[i], 0xFFFFFFFFu, 0u, 0u)) {
                return;
            }
        }
        if (g == 4u) {
            n64p_checkpoint(&rec);
        }
    }
    n64p_finish(&rec);
}
