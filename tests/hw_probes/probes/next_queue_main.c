#include "../common/probe_common.h"

extern void probe_queue(uint32_t out[115]);

#define BUSY 0x40000000u
#define BOTH 0xc0000001u
#define TRIAL(status, large, irq) \
    BUSY, 4, status, status, 0, BUSY, large, 1, irq, 0, 0, 4, 4, 0, 0, 0

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[] = {
        0x51553031, 0, 0,
        TRIAL(BUSY, 1, 0),
        TRIAL(BOTH, 0, 4), TRIAL(BOTH, 0, 4), TRIAL(BOTH, 0, 4),
        TRIAL(BOTH, 1, 4), TRIAL(BOTH, 1, 4), TRIAL(BOTH, 1, 4),
    };
    _Static_assert(sizeof(expected) == 115 * sizeof(uint32_t), "queue record count");
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-QUEUE-SILENT";
#else
    const char *label = "NEXT-QUEUE";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1);
    uint32_t out[115];
    for (uint32_t i = 0; i < 115; ++i) out[i] = 0xffffffffu;
    probe_queue(out);
    uint32_t count = out[0] == expected[0] ? 115 : 1;
    for (uint32_t i = 0; i < count; ++i) {
        uint32_t id = i < 3 ? 1320 : 1321 + (i-3)/16;
        uint32_t index = i < 3 ? i : (i-3)%16;
        if (n64p_record_expected(&rec, id, index, expected[i], out[i],
                                 0xffffffffu, 0, 0)) return;
        if (i == 66) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
