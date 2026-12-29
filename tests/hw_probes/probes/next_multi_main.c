#include "../common/probe_common.h"

extern void probe_multi(uint32_t out[123]);

static uint32_t prediction(uint32_t id, uint32_t i) {
    static const uint32_t boot[] = {0x4d554c31, 0, 0x34000000};
    static const uint32_t setup[] = {0, 33, 33, 0x400};
    static const uint32_t handler[] = {0x400, 0x403, 1, 33};
    static const uint32_t pending[5][4] = {
        {32, 0, 0, 0},     /* SP then DP */
        {1, 0, 0, 0},      /* DP then SP */
        {32, 0, 1, 0},     /* SP raised again and cleared under EXL */
        {32, 0, 1, 1},     /* SP raised again and left pending */
        {32, 32, 32, 32}   /* DP left pending */
    };
    if (id == 1600) return boot[i];
    if (i < 4) return setup[i];
    if (i == 4) return id >= 1604 ? 2 : 1;
    if (i < 9) return handler[i - 5];
    if (i < 17) {
        uint32_t bits = pending[id - 1601][(i - 9) / 2];
        return (i & 1) ? bits : (bits ? 0x400 : 0);
    }
    if (i < 21) {
        if (id < 1604) return 0;
        return i == 20 ? pending[id - 1601][3] : handler[i - 17];
    }
    return i == 21 ? 0x401 : 0;
}

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-MULTI-SILENT";
#else
    const char *label = "NEXT-MULTI";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[123];
    for (uint32_t i = 0; i < 123; ++i) out[i] = 0;
    probe_multi(out);
    for (uint32_t i = 0; i < 123; ++i) {
        uint32_t id = i < 3 ? 1600 : 1601 + (i - 3) / 24;
        uint32_t index = i < 3 ? i : (i - 3) % 24;
        if (n64p_record_expected(&rec, id, index, prediction(id, index), out[i],
                                 0xffffffffu, 0, 0)) return;
        if (i == 50) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
