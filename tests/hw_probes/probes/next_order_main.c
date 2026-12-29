/* See order.py for packed fields. Latency UNPINNED. */
#include "../common/probe_common.h"

extern void probe_order(uint32_t out[241]);

static uint32_t control(uint32_t arm, uint32_t raw) {
    /* Other sources and the rest of SP_STATUS may have unrelated state. */
    if (arm == 6 || arm == 7) raw &= 1;
    return ((raw & 0x3fffu) << 18) | (raw > 0x3fffu ? 0x100 : 0);
}

static uint32_t expected(uint32_t arm, uint32_t action) {
    static const uint32_t transitions[] = {0x1281, 0x0c83, 0x1282, 0x1c03};
    static const uint32_t results[] = {0, 0, 0x1234, 0x1234, 0x1234, 0, 0, 1, 1152, 128};
    uint32_t value = results[arm];
    if (arm == 5) value = action != 0;
    if (arm == 6) value = action != 2;
    return transitions[action] | (value << 18);
}

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-ORDER-SILENT";
#else
    const char *label = "NEXT-ORDER";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[241];
    for (uint32_t i = 0; i < 241; ++i) out[i] = 0xffffffffu;
    probe_order(out);
    for (uint32_t i = 0; i < 121; ++i) {
        uint32_t id = i ? 2150 + (i - 1) / 4 : 2180;
        uint32_t index = i ? (i - 1) % 4 : 0;
        uint32_t word = i ? expected(id % 10, index) : 0x1234;
        uint32_t result = i ? out[2 * i - 1] | control(id % 10, out[2 * i]) : out[0];
        if (n64p_record_expected(&rec, id, index, word, result,
                                 0xffffffffu, 0, 0)) return;
        if (i == 60) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
