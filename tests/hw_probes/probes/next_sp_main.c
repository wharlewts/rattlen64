/* All observations precede the first checkpoint. */
#include "../common/probe_common.h"

extern void probe_sp(uint32_t out[42]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[] = {
        0x53503031,
        0, 1, 0,
        0x1357, 0x2468, 0x369a, 0x48bc, 0,
        0x7777, 0x1357, 0x2468, 0x7777, 0x7777, 0x369a, 0x48bc, 0x7777, 0,
        0x135e, 3, 0,
        0x2470, 0x43, 1,
        0, 1, 0x400,
        0, 0, 1,
        1, 0x400, 0, 1,
        0x250088, 0x21, 0x20, 0x400,
        1, 0, 0, 0
    };
    static const uint32_t starts[] = {0, 1, 4, 9, 18, 21, 24, 27, 30, 34, 38, 42};
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-SP-SILENT";
#else
    const char *label = "NEXT-SP";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[42];
    for (uint32_t i = 0; i < 42; ++i) out[i] = 0xffffffffu;
    probe_sp(out);
    for (uint32_t group = 0; group < 11; ++group) {
        uint32_t id = group ? 1029 + group : 1085;
        for (uint32_t i = starts[group]; i < starts[group + 1]; ++i) {
            if (n64p_record_expected(&rec, id, i - starts[group],
                                     expected[i], out[i], 0xffffffffu, 0, 0)) return;
        }
        if (group == 3 || group == 7) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
