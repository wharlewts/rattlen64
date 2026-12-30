/* Paired silicon tie-breaker probe driver: next_tiebreak8 (Case IDs 5299, 5200-5204).
 * 57 words total; all observations precede the first checkpoint.
 */
#include "../common/probe_common.h"

extern void probe_tiebreak8(uint32_t out[57]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[57] = {
        0x54423038u, 0x43100000u, 0x00000040u, 0xC3100001u, 0x00000040u, 0x43100000u,
        0x00000040u, 0x03100000u, 0x00000000u, 0x03100000u, 0x00000000u, 0x03100000u,
        0x00000000u, 0x00000080u, 0x00000084u, 0x00000084u, 0x00000080u, 0x00000081u,
        0x00000080u, 0x00000082u, 0x00000080u, 0x00000080u, 0x00000000u, 0x00000000u,
        0x00000C15u, 0x00000001u, 0x00000001u, 0x00000200u, 0x00000000u, 0x00000000u,
        0x00000000u, 0x00000042u, 0x00000001u, 0x00000000u, 0x0000000Au, 0x00010000u,
        0x00010000u, 0x00010000u, 0x00010000u, 0x00000000u, 0x00000000u, 0x00000000u,
        0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u,
        0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u,
        0x00000000u, 0x00000000u, 0x00000000u,
    };
    static const uint32_t starts[7] = { 0, 1, 13, 23, 35, 49, 57 };
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-TIEBREAK8-SILENT";
#else
    const char *label = "NEXT-TIEBREAK8";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[57];
    for (uint32_t i = 0; i < 57u; ++i) { out[i] = 0xFFFFFFFFu; }
    probe_tiebreak8(out);
    for (uint32_t g = 0; g < 6u; ++g) {
        uint32_t cid = g ? (5199u + g) : 5299u;
        for (uint32_t i = starts[g]; i < starts[g + 1u]; ++i) {
            if (n64p_record_expected(&rec, cid, i - starts[g],
                                     expected[i], out[i], 0xFFFFFFFFu, 0u, 0u)) {
                return;
            }
        }
        if (g == 2u) { n64p_checkpoint(&rec); }
    }
    n64p_finish(&rec);
}
