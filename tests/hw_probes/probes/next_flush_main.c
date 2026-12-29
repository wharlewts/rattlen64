/* Predict synchronous completion. Use discovery on a physical console. */
#include "../common/probe_common.h"

extern void probe_flush(uint32_t out[73]);

#define TRIAL(flush) 0, 0, flush, 1, 32, flush, 0x002e4000, 32, \
                    0, 0x002e4000, 32, 0, 0x002e4000, 32, 0, \
                    32, 0, 0x002e4108, 0, \
                    0x1357, 0x2468, 0xe9000000, 0xe9000000, 0x369c

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[] = {0x464c5331, TRIAL(0), TRIAL(4), TRIAL(0)};
    _Static_assert(sizeof expected == 73 * sizeof(uint32_t), "record count");
#ifdef SILENT_BUILD
    const char *label = "FLUSH-SILENT";
#else
    const char *label = "FLUSH";
#endif
    N64PRecorder rec;
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[73];
    for (uint32_t i = 0; i < 73; ++i) out[i] = 0xdeadbeef;
    probe_flush(out);
    if (n64p_record_expected(&rec, 1750, 0, expected[0], out[0], 0xffffffffu, 0, 0)) return;
    for (uint32_t j = 0; j < 3; ++j) {
        for (uint32_t i = 0; i < 24; ++i) {
            uint32_t k = 1 + j * 24 + i;
            if (n64p_record_expected(&rec, 1751 + j, i, expected[k], out[k], 0xffffffffu, 0, 0)) return;
        }
        if (j == 0) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
