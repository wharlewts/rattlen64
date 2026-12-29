/* Predict synchronous completion. Use discovery on a physical console. */
#include "../common/probe_common.h"

extern void probe_progress(uint32_t out[121]);

#define TRIAL(flush) 0, 0, flush, 0x002e4000, 32, flush, 0x002e4000, 32, \
                    flush, 0x002e4000, 32, flush, 0x002e4000, 32, \
                    0, 0x002e4000, 32, 0, 0x002e4000, 32, 0, \
                    32, 0, 0x002e4108, 0, \
                    0x1357, 0x2468, 0xe9000000, 0xe9000000, 0x369c

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[] = {0x50524731, TRIAL(0), TRIAL(4), TRIAL(4), TRIAL(0)};
    _Static_assert(sizeof expected == 121 * sizeof(uint32_t), "record count");
#ifdef SILENT_BUILD
    const char *label = "PROGRESS-SILENT";
#else
    const char *label = "PROGRESS";
#endif
    N64PRecorder rec;
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[121];
    for (uint32_t i = 0; i < 121; ++i) out[i] = 0xdeadbeef;
    probe_progress(out);
    if (n64p_record_expected(&rec, 2560, 0, expected[0], out[0], 0xffffffffu, 0, 0)) return;
    for (uint32_t j = 0; j < 4; ++j) {
        for (uint32_t i = 0; i < 30; ++i) {
            uint32_t k = 1 + j * 30 + i;
            if (n64p_record_expected(&rec, 2561 + j, i, expected[k], out[k], 0xffffffffu, 0, 0)) return;
        }
        if (j == 1) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
