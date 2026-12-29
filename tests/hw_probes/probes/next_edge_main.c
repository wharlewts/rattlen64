/* Model expectations only. The entire assembly kernel runs before logging. */
#include "../common/probe_common.h"

extern void probe_edge(uint32_t out[121]);

static uint32_t model_word(uint32_t group, uint32_t index) {
    const uint32_t wide = group == 2 || group == 3 || group == 5;
    const uint32_t stride = 2 + wide;
    const uint32_t slot = index % stride;
    const uint32_t input = index / stride;
    const uint32_t negative = input >= 4;
    const uint32_t rm = input & 3;
    const uint32_t minimum = wide ? 0x00100000 : 0x00800000;
    const uint32_t sign = 0x80000000;
    const uint32_t normal_cancel = group == 1 || group == 3;
    if (slot == stride - 1)
        return (normal_cancel ? 0x01000800 : 0x0100380c) | rm;
    if (slot == 1) return 0;  /* low half of the double */
    if (normal_cancel) return rm == 3 ? sign : 0;
    if (group >= 4) {
        const uint32_t outward = negative ? rm == 3 : rm == 2;
        return (negative ? sign : 0) | (outward ? minimum : 0);
    }
    if (rm == 2) return minimum;
    if (rm == 3) return sign | minimum;
    return 0;
}

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t counts[] = {16, 16, 24, 24, 16, 24};
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-EDGE-SILENT";
#else
    const char *label = "NEXT-EDGE";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[121];
    probe_edge(out);
    if (n64p_record_expected(&rec, 1087, 0, 0x0a00, out[0], 0xffffffffu, 0, 0)) return;
    uint32_t pos = 1;
    for (uint32_t group = 0; group < 6; ++group) {
        for (uint32_t i = 0; i < counts[group]; ++i) {
            if (n64p_record_expected(&rec, 1050 + group, i, model_word(group, i),
                                     out[pos++], 0xffffffffu, 0, 0)) return;
        }
        if (group < 5) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
