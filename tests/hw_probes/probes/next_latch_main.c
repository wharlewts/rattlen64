#include "../common/probe_common.h"

extern void probe_latch(uint32_t out[106]);

static uint32_t prediction(uint32_t id, uint32_t i) {
    static const uint32_t boot[] = {
        0x4c415431, 0, 0, 0, 0, 0, 0, 0x40000000, 0, 0
    };
    static const uint32_t fixed[] = {
        0x40000000, 0, 0, 0x40000000, 4, 0xc0000001, 0xc0000001, 0,
        0x40000000, 1, 4, 0, 0, 0
    };
    if (id == 2100) return boot[i];
    if (id >= 2105 && (i == 8 || i == 9)) return 0;
    if (i < 14) return fixed[i];
    if (i == 14) return (id & 1) ? 0x2a0800 : 0x2a1000;
    if (id < 2103) return 0;
    return (id & 1) ? 0x2a1000 : 0x2a0800;
}

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-LATCH-SILENT";
#else
    const char *label = "NEXT-LATCH";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[106];
    for (uint32_t i = 0; i < 106; ++i) out[i] = 0;
    probe_latch(out);
    for (uint32_t i = 0; i < 106; ++i) {
        uint32_t id = i < 10 ? 2100 : 2101 + (i - 10) / 16;
        uint32_t index = i < 10 ? i : (i - 10) % 16;
        if (n64p_record_expected(&rec, id, index, prediction(id, index), out[i],
                                 0xffffffffu, 0, 0)) return;
        if (i == 57) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
