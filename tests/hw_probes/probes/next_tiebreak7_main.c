/* Paired silicon tie-breaker probe driver: next_tiebreak7 (Case IDs 5199, 5100-5107).
 * All observations precede the first checkpoint.
 * Guest expectations match current rattlen64 baseline; observe mode records all
 * 75 words cleanly without fail-fast for physical N64 & 4-emulator comparison.
 */
#include "../common/probe_common.h"

extern void probe_tiebreak7(uint32_t out[75]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[75] = {
        /* 5199 ( 1): Preflight magic "TB07" */
        0x54423037u,

        /* 5100 (10): exec_cache_n64 unaligned VA & Index CACHE on unmapped KUSEG */
        0x01104001u, 0x01104001u, 0x01202000u, 0x01104001u, 0x01104001u,
        0x01104002u, 0x01104003u, 0x01104001u, 0x01202000u, 0x01104001u,

        /* 5101 ( 8): Unmapped 0xA500_0508 (64DD) & 0xB0FF_B000 (OOB PI ROM) */
        0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u,
        0x00000000u, 0x00000000u, 0x80371240u, 0x00000000u,

        /* 5102 (10): SP_PC_REG write while running & mtc0 zero, SP_SEMAPHORE in jr delay slot */
        0x00000000u, 0x00002222u, 0x0000004Cu, 0x00000040u, 0x00002222u,
        0x0000004Cu, 0x00000000u, 0x00000001u, 0x00000000u, 0x00000000u,

        /* 5103 ( 8): PI_STATUS = 0x01 (PI_STATUS_RESET) abort during active 64 KB PI DMA */
        0x00000000u, 0x00000000u, 0x00000008u, 0x00000010u,
        0x00000008u, 0x00000010u, 0x00000000u, 0x00000000u,

        /* 5104 ( 8): Uncached Cart ROM SB/SH write-latch high-byte bleed */
        0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u,
        0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u,

        /* 5105 (12): VR4300i Status.RE=1 (Reverse-Endian in User Mode) */
        0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u,
        0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u,
        0x00010002u, 0x00000011u, 0x00001122u, 0x11223344u,

        /* 5106 (10): 2-stage TLB Refill (V=0) -> TLB Invalid handoff + C0_WIRED=2 tlbwr */
        0x00000002u, 0x00000002u, 0x00000002u, 0x00000001u, 0x00000002u,
        0x00020000u, 0x00100000u, 0x00102000u, 0x00020101u, 0x00000000u,

        /* 5107 ( 8): 1-step combined RSP mtc0 COP0_DP_STATUS = SET_XBUS|CLR_FREEZE (0x06) */
        0x00000000u, 0x00000002u, 0x00000001u, 0x00000001u,
        0x00000008u, 0x00000020u, 0x00000001u, 0x00000000u,
    };
    static const uint32_t starts[10] = {
        0, 1, 11, 19, 29, 37, 45, 57, 67, 75
    };

    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-TIEBREAK7-SILENT";
#else
    const char *label = "NEXT-TIEBREAK7";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);

    uint32_t out[75];
    for (uint32_t i = 0; i < 75u; ++i) {
        out[i] = 0xFFFFFFFFu;
    }
    probe_tiebreak7(out);

    for (uint32_t g = 0; g < 9u; ++g) {
        uint32_t cid = g ? (5099u + g) : 5199u;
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
