/* Predict synchronous completion. Use discovery on a physical console. */
#include "../common/probe_common.h"

extern void probe_terminal(uint32_t out[125]);

#define TRIAL(end, flag) 0, 0, flag, end, 32, flag, end, 32, flag, end, 32, \
                        (flag << 8) | 32, end, (flag << 8) | 32, end, \
                        (flag << 8) | 32, end, (flag << 8) | 32, end, \
                        32, end, 0, 32, 0, 0x002e4108, 0, \
                        0x1357, 0x2468, 0xe9000000, 0xe9000000, 0x369c

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[] = {
        0x54455231, TRIAL(0x002e0230, 0), TRIAL(0x002e0230, 4),
        TRIAL(0x002e0270, 4), TRIAL(0x002e0270, 0)
    };
    _Static_assert(sizeof expected == 125 * sizeof(uint32_t), "record count");
#ifdef SILENT_BUILD
    const char *label = "TERMINAL-SILENT";
#else
    const char *label = "TERMINAL";
#endif
    N64PRecorder rec;
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[125];
    for (uint32_t i = 0; i < 125; ++i) out[i] = 0xdeadbeef;
    probe_terminal(out);
    if (n64p_record_expected(&rec, 2620, 0, expected[0], out[0], 0xffffffffu, 0, 0)) return;
    for (uint32_t j = 0; j < 4; ++j) {
        for (uint32_t i = 0; i < 31; ++i) {
            uint32_t k = 1 + j * 31 + i;
            if (n64p_record_expected(&rec, 2621 + j, i, expected[k], out[k], 0xffffffffu, 0, 0)) return;
        }
        if (j == 1) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
