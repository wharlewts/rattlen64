/* Timing is UNPINNED. These are model predictions, see fine.py for the bit fields. */
#include "../common/probe_common.h"
extern void probe_fine(uint32_t out[79]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-FINE-SILENT";
#else
    const char *label = "NEXT-FINE";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[79];
    for (uint32_t i = 0; i < 79; ++i) out[i] = 0xffffffffu;
    probe_fine(out);
    for (uint32_t i = 0; i < 79; ++i) {
        uint32_t id = i ? 1300 + (i - 1) / 6 : 1313;
        uint32_t index = i ? (i - 1) % 6 : 0;
        uint32_t word = i ? 0x201u : 0x46494e31u;
        if (n64p_record_expected(&rec, id, index, word, out[i],
                                 0xffffffffu, 0, 0)) return;
        if (i == 36) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
