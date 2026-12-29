/* This experiment publishes only raw discovery words. Never promote a
 * Count sum or VI_CURRENT bracket to a fixed regression expectation. */
#include "../common/probe_common.h"

#if VI_SPAN == 160
#define VI_CASE 2720
#define VI_LABEL "VI ISO 160"
#elif VI_SPAN == 240
#define VI_CASE 2740
#define VI_LABEL "VI ISO 240"
#else
#error unknown nominal VI span
#endif

extern void probe_viiso(uint32_t out[128]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
    n64p_init(&rec, VI_LABEL, reset_type, ram_bytes, 1u);
    uint32_t out[128];
    for (uint32_t i = 0; i < 128; ++i) out[i] = 0xdeadbeef;
    if (ram_bytes == 0x00800000u) probe_viiso(out);
    uint32_t i = 0;
    for (uint32_t group = 0; group < 18; ++group) {
        uint32_t count = group == 0 ? 10 : group == 17 ? 6 : 7;
        for (uint32_t j = 0; j < count; ++j) {
            n64p_record_discovery(&rec, VI_CASE + group, j, out[i++], 0u);
        }
        if (group == 8) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
