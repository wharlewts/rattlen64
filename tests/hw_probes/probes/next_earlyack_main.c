/* Predict synchronous completion. Use discovery on a physical console. */
#include "../common/probe_common.h"

extern void probe_earlyack(uint32_t out[125]);

#define TRIAL(end, pending) 0, 0, 0, end, 32, 0, end, 32, 0, end, 32, \
                            (pending << 25) | 32, end, pending, end, pending, end, \
                            pending, end, pending, end, 0, 32, 0, 0x002e4108, 0, \
                            0x1357, 0x2468, 0xe9000000, 0xe9000000, 0x369c

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[] = {
        0x45414b31, TRIAL(0x002e0230, 32u), TRIAL(0x002e0230, 0u),
        TRIAL(0x002e0270, 0u), TRIAL(0x002e0270, 32u)
    };
    _Static_assert(sizeof expected == 125 * sizeof(uint32_t), "record count");
#ifdef SILENT_BUILD
    const char *label = "EARLYACK-SILENT";
#else
    const char *label = "EARLYACK";
#endif
    N64PRecorder rec;
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[125];
    for (uint32_t i = 0; i < 125; ++i) out[i] = 0xdeadbeef;
    probe_earlyack(out);
    if (n64p_record_expected(&rec, 2760, 0, expected[0], out[0], 0xffffffffu, 0, 0)) return;
    for (uint32_t j = 0; j < 4; ++j) {
        for (uint32_t i = 0; i < 31; ++i) {
            uint32_t k = 1 + j * 31 + i;
            if (n64p_record_expected(&rec, 2761 + j, i, expected[k], out[k], 0xffffffffu, 0, 0)) return;
        }
        if (j == 1) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
