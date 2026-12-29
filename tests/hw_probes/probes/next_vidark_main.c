/* This experiment publishes only raw discovery words. Never promote a
 * Count sum or VI_CURRENT bracket to a fixed regression expectation. */
#include "../common/probe_common.h"

#define VI_CASE 2520

extern void probe_vidark(uint32_t out[124]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
    n64p_init(&rec, "VI DARK", reset_type, ram_bytes, 1u);
    uint32_t out[124];
    for (uint32_t i = 0; i < 124; ++i) out[i] = 0xdeadbeef;
    if (ram_bytes == 0x00800000u) probe_vidark(out);
    uint32_t i = 0;
    for (uint32_t group = 0; group < 18; ++group) {
        uint32_t count = group == 0 ? 8 : group == 17 ? 4 : 7;
        for (uint32_t j = 0; j < count; ++j) {
            n64p_record_discovery(&rec, VI_CASE + group, j, out[i++], 0u);
        }
        if (group == 8) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
