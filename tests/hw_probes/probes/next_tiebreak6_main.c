/* Paired Wave-4 silicon tie-breaker probe driver: next_tiebreak6 (Case IDs 5099, 5000-5010).
 * All observations precede the first checkpoint.
 * Guest expectations match current rattlen64 baseline; observe mode records all
 * 101 words cleanly without fail-fast for physical N64 & 4-emulator comparison.
 */
#include "../common/probe_common.h"

extern void probe_tiebreak6(uint32_t out[101]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[101] = {
        /* 5099 ( 1): Preflight magic "TB06" */
        0x54423036u,

        /* 5000 (10): W4-RSP-01 — RSP SU branch-in-delay-slot */
        0x00000030u, 0x00000040u, 0x00000030u, 0x00000040u, 0x00000030u,
        0x00000040u, 0x00000006u, 0x00000040u, 0x00000030u, 0x00000004u,

        /* 5001 (10): W4-MI-01 — MI_INTR_MASK simultaneous SET+CLEAR pairs */
        0x00000000u, 0x00000001u, 0x00000000u, 0x00000000u, 0x00000000u,
        0x00000000u, 0x00000000u, 0x00000015u, 0x0000002Au, 0x0000003Fu,

        /* 5002 ( 8): W4-MI-02 — MI_MODE init_length[6:0] & 0x180 conflict */
        0x00000000u, 0x00000000u, 0x000000AAu, 0x0000002Au,
        0x00000000u, 0x00000080u, 0x00000000u, 0x000000AAu,

        /* 5003 ( 8): W4-VI-01 & W4-VI-02 — VI_CTRL mask & VI_CTRL==0 IRQ */
        0x00010000u, 0x0001FFFCu, 0x0001FFFFu, 0x00000408u,
        0x00000000u, 0x00000408u, 0x00000001u, 0x00000408u,

        /* 5004 (12): W4-PI-01 — PI_RD_LEN unaligned post-DMA regs */
        0x00240008u, 0x13E00002u, 0x00240008u, 0x13E00008u,
        0x00240008u, 0x13E00002u, 0x00240008u, 0x13E00004u,
        0x00240010u, 0x13E0000Cu, 0x00240088u, 0x13E00080u,

        /* 5005 ( 8): W4-RSP-02 — RSP MTC0 c11 (DPC_STATUS) SET+CLEAR pairs */
        0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u,
        0x00000001u, 0x00000002u, 0x00000004u, 0x00000003u,

        /* 5006 (10): W4-CACHE-01 — MI Repeat + dirty D-cache WB & 8KiB eviction */
        0xCFFF81EAu, 0x00000000u, 0xAA110000u, 0x11110002u, 0xF05623E9u,
        0x0000000Fu, 0xAAAA000Fu, 0xF05623E9u, 0x0000000Fu, 0xAAAA000Fu,

        /* 5007 ( 8): W4-CACHE-02 — MI Repeat + unaligned KSEG1 SWL/SWR */
        0x11110000u, 0x00000000u, 0x11EE0000u, 0x11110001u,
        0x11EEFF12u, 0xFFEEFF12u, 0xFF110000u, 0xFF120000u,

        /* 5008 (10): W4-EXC-01 — WatchLo ($18) ExcCode=23 & deferred Cause.WP */
        0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u,
        0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u, 0xFFFFFFFBu,

        /* 5009 (10): W4-EXC-02 — User/Sup CU0=0 CACHE & invalid COP0 */
        0x0001102Cu, 0x0001102Cu, 0x0001102Cu, 0x0001102Cu, 0x0001102Cu,
        0x0001102Cu, 0x0001102Cu, 0x0001102Cu, 0x0001102Cu, 0x0001102Cu,

        /* 5010 ( 6): W4-EXC-04/05 — MUL.S overflow FPE FCSR & Config.EP mask */
        0x10005200u, 0x11005200u, 0x11005080u,
        0x7006E463u, 0x7F06E463u, 0x7506E463u,
    };
    static const uint32_t starts[13] = {
        0, 1, 11, 21, 29, 37, 49, 57, 67, 75, 85, 95, 101
    };

    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-TIEBREAK6-SILENT";
#else
    const char *label = "NEXT-TIEBREAK6";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);

    uint32_t out[101];
    for (uint32_t i = 0u; i < 101u; ++i) {
        out[i] = 0xFFFFFFFFu;
    }
    probe_tiebreak6(out);

    for (uint32_t g = 0u; g < 12u; ++g) {
        uint32_t cid = g ? (4999u + g) : 5099u;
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
