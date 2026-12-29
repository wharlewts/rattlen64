/* Offline EMUX transport only. No cart publishing or console entry. */
#include "../common/probe_common.h"

#ifndef SILENT_BUILD
#error "next_overlap requires the standalone silent model build"
#endif

extern void probe_overlap(uint32_t out[32]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
    n64p_init(&rec, "OVERLAP-MODEL", reset_type, ram_bytes, 1u);
    if (!rec.emux_caps || ram_bytes != (8u << 20)) return;
    uint32_t out[32];
    for (uint32_t i = 0; i < 32; ++i) out[i] = 0xdeadbeef;
    probe_overlap(out);
    for (uint32_t i = 0; i < 32; ++i) {
        uint32_t id = i < 5 ? 2800 : i < 17 ? 2801 : i < 29 ? 2802 : 2803;
        uint32_t start = id == 2800 ? 0 : id == 2801 ? 5 : id == 2802 ? 17 : 29;
        n64p_record_discovery(&rec, id, i - start, out[i], 0);
    }
    n64p_finish(&rec);
}
