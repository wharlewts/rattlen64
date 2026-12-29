#include "../common/probe_common.h"

extern void probe_irq(uint32_t out[123]);

static uint32_t prediction(uint32_t id, uint32_t i) {
    static const uint32_t boot[] = {0x49525131, 0, 0x34000000};
    static const uint32_t source[] = {16, 32, 4, 8, 8};
    static const uint32_t sample[] = {0xcafebabe, 0x250008, 0, 64, 320};
    static const uint32_t fixed[] = {
        0, 0, 0, 0, 0x401, 0, 1, 0x400, 0x400, 0x400, 0, 0,
        1, 0x400, 0x403, 1, 0, 0, 0x401, 0, 0, 0, 0, 0x34000000
    };
    if (id == 1280) return boot[i];
    if (i == 2) return sample[id-1281];
    if (i == 1 || i == 10 || i == 11 || i == 16 || i == 17 || i == 21)
        return source[id-1281];
    return fixed[i];
}

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-IRQ-SILENT";
#else
    const char *label = "NEXT-IRQ";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[123];
    for (uint32_t i = 0; i < 123; ++i) out[i] = 0;
    probe_irq(out);
    for (uint32_t i = 0; i < 123; ++i) {
        uint32_t id = i < 3 ? 1280 : 1281 + (i - 3) / 24;
        uint32_t index = i < 3 ? i : (i - 3) % 24;
        if (n64p_record_expected(&rec, id, index, prediction(id, index), out[i],
                                 0xffffffffu, 0, 0)) return;
        if (i == 50) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
