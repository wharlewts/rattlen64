/* Timing is UNPINNED. These are model predictions, see gap.py for the bit fields. */
#include "../common/probe_common.h"
extern void probe_gap(uint32_t out[65]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-GAP-SILENT";
#else
    const char *label = "NEXT-GAP";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[65];
    for (uint32_t i = 0; i < 65; ++i) out[i] = 0xffffffffu;
    probe_gap(out);
    for (uint32_t i = 0; i < 65; ++i) {
        uint32_t id = i ? 1180 + (i - 1) / 8 : 1188;
        uint32_t index = i ? (i - 1) % 8 : 0;
        uint32_t word = i ? 0x201u : 0x47415031u;
        if (n64p_record_expected(&rec, id, index, word, out[i],
                                 0xffffffffu, 0, 0)) return;
        if (i == 32) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
