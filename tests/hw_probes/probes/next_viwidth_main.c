/* This experiment publishes only raw discovery words. Never promote a
 * Count sum or VI_CURRENT bracket to a fixed regression expectation. */
#include "../common/probe_common.h"

#if VI_POSITION == 160
#define VI_CASE 2900
#define VI_LABEL "VI POS 160"
#elif VI_POSITION == 240
#define VI_CASE 2920
#define VI_LABEL "VI POS 240"
#elif defined(VI_SCALE_HOLDOUT)
#define VI_CASE 2600
#define VI_LABEL "VI SCALE"
#else
#define VI_CASE 2580
#define VI_LABEL "VI WIDTH"
#endif

extern void probe_viwidth(uint32_t out[128]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
    n64p_init(&rec, VI_LABEL, reset_type, ram_bytes, 1u);
    uint32_t out[128];
    for (uint32_t i = 0; i < 128; ++i) out[i] = 0xdeadbeef;
    if (ram_bytes == 0x00800000u) probe_viwidth(out);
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
