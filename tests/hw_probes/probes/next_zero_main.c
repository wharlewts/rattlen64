#include "../common/probe_common.h"

extern void probe_zero(uint32_t out[124]);

static uint32_t prediction(uint32_t id, uint32_t i) {
    static const uint32_t control[] = {0x5a455231, 0, 0, 0};
    static const uint32_t panel[3][3][4] = {
        {{0, 0, 0, 0},
         {0, 0x40000044, 0x40000040, 0},
         {0, 0x40000084, 0x40000080, 0}},
        {{0x40000100, 0x40000100, 0x40000100, 0},
         {0x40000100, 0xc0000101, 0x40000044, 0},
         {0x40000100, 0xc0000101, 0x40000084, 0}},
        {{0xc0000101, 0xc0000101, 4, 0},
         {0xc0000101, 0xc0000101, 0x40000044, 0},
         {0xc0000101, 0xc0000101, 0x40000084, 0}},
    };
    if (id == 2250) return control[i];
    uint32_t j = (id - 2251) % 10;
    return panel[(id - 2251) / 10][j < 8 ? 0 : j - 7][i];
}

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-ZERO-SILENT";
#else
    const char *label = "NEXT-ZERO";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[124];
    for (uint32_t i = 0; i < 124; ++i) out[i] = 0xffffffffu;
    probe_zero(out);
    for (uint32_t i = 0; i < 124; ++i) {
        uint32_t id = 2250 + i / 4;
        uint32_t index = i % 4;
        if (n64p_record_expected(&rec, id, index, prediction(id, index), out[i],
                                 0xffffffffu, 0, 0)) return;
        if (i == 83) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
