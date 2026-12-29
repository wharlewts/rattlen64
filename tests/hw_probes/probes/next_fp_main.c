/* N64P publication only. All guest operations live in next_fp_asm.S. */
#include "../common/probe_common.h"

extern void probe_fp(uint32_t out[39]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[] = {
        0x0a00,
        0x40600000, 0xbf000000, 0x40400000, 0x3f400000, 0x40000000, 0,
        0xc0e00000, 0xc01c0000, 0, 0xfffffff9, 0x3ff80000, 0x3fc00000,
        0x00800000, 0, 0x00800000, 0,
        0x80000000, 0, 0x80000000, 0x80000000, 0x80000000,
        2, 0x1004, 2, 0x1005, 3, 0x1006, 2, 0x1007, 0x7f800000, 0x8020, 0x20, 0,
        0, 0x70001234, 0, 0x300, 0
    };
    static const uint32_t ids[] = {1084, 1024, 1025, 1026, 1027, 1028, 1029};
    static const uint32_t starts[] = {0, 1, 7, 13, 17, 22, 34, 39};
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-FP-SILENT";
#else
    const char *label = "NEXT-FP";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[39];
    probe_fp(out);
    for (uint32_t group = 0; group < 7; ++group) {
        for (uint32_t i = starts[group]; i < starts[group + 1]; ++i) {
            if (n64p_record_expected(&rec, ids[group], i - starts[group],
                                     expected[i], out[i], 0xffffffffu, 0, 0)) return;
        }
        if (group < 6) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
