/* All measured instructions run before N64P publication. */
#include "../common/probe_common.h"

extern void probe_rg(uint32_t out[22]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[] = {
        0x52473031,
        1, 3, 1, 2,
        0xffffff89, 0x89, 0xffff89ab, 0x89ab, 0x89abcdef,
        0x8957cdef, 0x89571357, 0x57571357,
        0x1111, 0x1111, 0x3333, 0x2222, 0x3333, 0x3333, 0x4444, 0x5555, 0x6666
    };
    static const uint32_t ids[] = {1083, 1021, 1022, 1023};
    static const uint32_t starts[] = {0, 1, 5, 13, 22};
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-RG-SILENT";
#else
    const char *label = "NEXT-RG";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[22];
    probe_rg(out);
    for (uint32_t group = 0; group < 4; ++group) {
        for (uint32_t i = starts[group]; i < starts[group + 1]; ++i) {
            if (n64p_record_expected(&rec, ids[group], i - starts[group],
                                     expected[i], out[i], 0xffffffffu, 0, 0)) return;
        }
        if (group < 3) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
