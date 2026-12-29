/* Render and transmit only after VI timing and comparator restoration. */
#include "../common/probe_common.h"

extern void probe_line(uint32_t out[23]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[] = {
        0x4c4e3031, 1022, 0,
        80, 0, 8, 80, 84, 8, 0, 84,
        160, 0, 8, 160, 164, 8, 0, 164,
        0, 0, 0, 0
    };
    static const uint32_t starts[] = {0, 1, 3, 11, 19, 23};
    _Static_assert(sizeof(expected) == 23 * sizeof(uint32_t), "VI record count");
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-LINE-SILENT";
#else
    const char *label = "NEXT-LINE";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[23];
    for (uint32_t i = 0; i < 23; ++i) out[i] = 0xffffffffu;
    probe_line(out);
    /* In discovery mode publish only the failing stage on timeout.
     * Such a partial capture cannot pass the full-length audit. */
    uint32_t groups = out[0] == expected[0] ? 5 : 1;
    for (uint32_t group = 0; group < groups; ++group) {
        for (uint32_t i = starts[group]; i < starts[group+1]; ++i) {
            if (n64p_record_expected(&rec, 1260 + group, i - starts[group],
                                     expected[i], out[i], 0xffffffffu, 0, 0)) return;
        }
        if (group == 2) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
