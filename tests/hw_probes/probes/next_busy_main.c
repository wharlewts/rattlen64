/* Standalone one-shot, final block only. Never publish an unarmed reset. */
#include "../common/probe_common.h"
#ifndef SILENT_BUILD
#error "next_busy only supports the standalone silent build"
#endif

extern uint32_t probe_busy(uint32_t out[32], uint32_t reset_type,
                           uint32_t ram_bytes, const uint32_t nonce[2]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
    n64p_init(&rec, "BUSY-ONE", reset_type, ram_bytes, 1u);
    uint32_t out[32];
    uint32_t nonce[] = {rec.nonce_hi, rec.nonce_lo};
    for (uint32_t i = 0; i < 32; ++i) out[i] = 0xdeadbeef;
    if (!probe_busy(out, reset_type, ram_bytes, nonce)) return;
    for (uint32_t i = 0; i < 32; ++i) {
        uint32_t id = i < 5 ? 2820 : i < 17 ? 2821 : i < 29 ? 2822 : 2823;
        uint32_t start = id == 2820 ? 0 : id == 2821 ? 5 : id == 2822 ? 17 : 29;
        n64p_record_discovery(&rec, id, i - start, out[i], 0);
    }
    n64p_finish(&rec);
}
