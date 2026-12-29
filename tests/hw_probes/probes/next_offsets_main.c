/* Timing is UNPINNED. These are model predictions, see offsets.py for the bit fields. */
#include "../common/probe_common.h"
extern void probe_offsets(uint32_t out[101]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-OFFSETS-SILENT";
#else
    const char *label = "NEXT-OFFSETS";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[101];
    for (uint32_t i = 0; i < 101; ++i) out[i] = 0xffffffffu;
    probe_offsets(out);
    for (uint32_t i = 0; i < 101; ++i) {
        uint32_t id = i ? 1430 + (i - 1) / 4 : 1455;
        uint32_t index = i ? (i - 1) % 4 : 0;
        uint32_t word = i ? 0x201u : 0x4f465331u;
        if (n64p_record_expected(&rec, id, index, word, out[i],
                                 0xffffffffu, 0, 0)) return;
        if (i == 50) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
