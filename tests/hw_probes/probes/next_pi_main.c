/* All PI activity under test has finished before result publication. */
#include "../common/probe_common.h"

extern void probe_pi(uint32_t out[37]);

#define TRANSFER(BASE) \
    0, 0, BASE + 2, BASE + 3, BASE + 4, BASE + 5, 0, 0x10, \
    BASE, BASE + 1, 0xcafebabe, 0x1337c0de, 0x0badf00d, 0xfaceb00c, \
    BASE + 6, BASE + 7, 0, 0

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[] = {0x50493031, TRANSFER(0x4100), TRANSFER(0x6200)};
    static const uint32_t starts[] = {0, 1, 3, 7, 9, 17, 19, 21, 25, 27, 35, 37};
    _Static_assert(sizeof(expected) == 37 * sizeof(uint32_t), "PI record count");
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-PI-SILENT";
#else
    const char *label = "NEXT-PI";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[37];
    for (uint32_t i = 0; i < 37; ++i) out[i] = 0xffffffffu;
    probe_pi(out);
    for (uint32_t group = 0; group < 11; ++group) {
        uint32_t id = group ? 1149 + group : 1123;
        for (uint32_t i = starts[group]; i < starts[group + 1]; ++i) {
            if (n64p_record_expected(&rec, id, i - starts[group],
                                     expected[i], out[i], 0xffffffffu, 0, 0)) return;
        }
        if (group == 5) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
