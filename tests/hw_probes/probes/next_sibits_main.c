/* SI address readback. Both address windows require an 8 MiB run. */
#include "../common/probe_common.h"

extern void probe_sibits(uint32_t out[119]);

#define PAIR(addr) ((addr) & 0x00fffffcu), ((addr) & 0x00fffffcu)
#define GUARD PAIR(0x0027a9c0)
#define RUN(base,step) GUARD, PAIR(base), PAIR(base + step), \
                       PAIR(base + 2 * step), PAIR(base + 3 * step), \
                       PAIR(base + 4 * step), PAIR(base + 5 * step), \
                       PAIR(base + 6 * step), PAIR(base + 7 * step), GUARD, 0, 0

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[] = {
        0x53494231, 0, 0, 0, 0,
        RUN(0x00275480, 1), RUN(0x00675487, -1), RUN(0x00675488, 1),
        RUN(0x0027548f, -1), RUN(0x00275487, -1),
        PAIR(0x00275480), 0, 0
    };
    static const uint32_t starts[] = {0, 5, 27, 49, 71, 93, 115, 119};
    _Static_assert(sizeof expected == 119 * sizeof(uint32_t), "record count");
#ifdef SILENT_BUILD
    const char *label = "SIBITS-SILENT";
#else
    const char *label = "SIBITS";
#endif
    N64PRecorder rec;
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[119];
    for (uint32_t i = 0; i < 119; ++i) out[i] = 0xdeadbeef;
    if (ram_bytes == 0x00800000u) probe_sibits(out);
    for (uint32_t group = 0; group < 7; ++group) {
        for (uint32_t i = starts[group]; i < starts[group + 1]; ++i) {
            if (n64p_record_expected(&rec, 1950 + group, i - starts[group],
                                     expected[i], out[i], 0xffffffffu, 0, 0)) return;
        }
        if (group == 2) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
