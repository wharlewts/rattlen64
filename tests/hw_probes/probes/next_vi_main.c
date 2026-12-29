/* No publication or checkpoint inside the measured kernel. */
#include "../common/probe_common.h"

extern void probe_vi(uint32_t out[28]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[] = {
        0x56493031,
        0x320c, 0x240000, 320,
        0x320e, 0x240000, 320,
        0x1357, 0x2468, 0x1357, 0x2468,
        0x340010, 0x1357, 0x2468,
        0x320c, 0x240000, 320,
        0x369a, 0x48cd, 0x1357, 0x2468,
        0x369a, 0x48cd,
        0, 0, 0, 2, 0
    };
    static const uint32_t starts[] = {0, 1, 4, 7, 11, 14, 17, 21, 23, 26, 27, 28};
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-VI-SILENT";
#else
    const char *label = "NEXT-VI";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[28];
    probe_vi(out);
    for (uint32_t group = 0; group < 11; ++group) {
        uint32_t id = group ? 1039 + group : 1086;
        for (uint32_t i = starts[group]; i < starts[group + 1]; ++i) {
            if (n64p_record_expected(&rec, id, i - starts[group], expected[i],
                                     out[i], 0xffffffffu, 0, 0)) return;
        }
        if (group == 3 || group == 7) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
