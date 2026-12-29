#include "../common/probe_common.h"

extern void probe_maskall(uint32_t out[128]);

static uint32_t prediction(uint32_t id, uint32_t i) {
    static const uint32_t control[] = {0x4d410000, 0x34000000, 0x34000000, 0};
    static const uint32_t masks[] = {0, 63, 21, 42};
    static const uint32_t flip[] = {0xaaa, 0x555, 0x999, 0x666};
    if (id == 2200) return control[i];
    if (id >= 2205) {
        uint32_t initial = 8 * (id - 2205) + i;
        return 0x4000fc00u + 2048 * initial;
    }
    uint32_t initial = masks[id - 2201];
    uint32_t after = initial;
    uint32_t cmd = 0xfff;
    if (i == 0) { cmd = 0x555; after = 0; }
    if (i == 1) { cmd = 0xaaa; after = 63; }
    if (i >= 3 && i < 9) cmd = 3u << (2 * (i - 3));
    if (i >= 9) {
        cmd = flip[id - 2201] | (3u << (2 * (i - 9)));
        after ^= 63u ^ (1u << (i - 9));
    }
    return (cmd << 18) | (initial << 12) | (after << 6) | after;
}

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-MASKALL-SILENT";
#else
    const char *label = "NEXT-MASKALL";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[128];
    for (uint32_t i = 0; i < 128; ++i) out[i] = 0xffffffffu;
    probe_maskall(out);
    for (uint32_t i = 0; i < 128; ++i) {
        uint32_t id = i < 4 ? 2200 : i < 64 ? 2201 + (i - 4) / 15 : 2205 + (i - 64) / 8;
        uint32_t index = i < 4 ? i : i < 64 ? (i - 4) % 15 : (i - 64) % 8;
        if (n64p_record_expected(&rec, id, index, prediction(id, index), out[i],
                                 0xffffffffu, 0, 0)) return;
        if (i == 63) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
