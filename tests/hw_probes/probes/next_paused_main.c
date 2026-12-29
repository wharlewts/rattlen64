#include "../common/probe_common.h"

extern void probe_paused(uint32_t out[112]);

static uint32_t prediction(uint32_t id, uint32_t i) {
    static const uint32_t control[] = {0x50415531, 0, 0, 0};
    static const uint32_t small[] = {0, 0, 0, 0x40000040, 0x40000080, 0x40000200};
    const uint32_t one = 0x40000800, full = 0xc0000801;
    if (id == 2400) return control[i];
    if (i == 5) return 0;
    uint32_t active = small[(id - 2401) % 6];
    if (id <= 2406) {
        if (i == 0) return 0;
        return i <= 2 ? active | 4 : active;
    }
    if (i == 0) return (id <= 2412 ? one : full) | 4;
    return i == 4 ? active | 4 : full;
}

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-PAUSED-SILENT";
#else
    const char *label = "NEXT-PAUSED";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[112];
    for (uint32_t i = 0; i < 112; ++i) out[i] = 0xffffffffu;
    probe_paused(out);
    for (uint32_t i = 0; i < 112; ++i) {
        uint32_t id = i < 4 ? 2400 : 2401 + (i - 4) / 6;
        uint32_t index = i < 4 ? i : (i - 4) % 6;
        if (n64p_record_expected(&rec, id, index, prediction(id, index), out[i],
                                 0xffffffffu, 0, 0)) return;
        if (i == 75) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
