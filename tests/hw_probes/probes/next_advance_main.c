/* Offline discovery only. Distinct source addresses and inert WR64B frames. */
#include "../common/probe_common.h"

extern void probe_advance(uint32_t out[74]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
    n64p_init(&rec, "ADVANCE", reset_type, ram_bytes, 1u);
    uint32_t out[74];
    for (uint32_t i = 0; i < 74; ++i) out[i] = 0xdeadbeef;
    if (ram_bytes == 0x00800000u && rec.nonce_hi && rec.nonce_lo)
        probe_advance(out);
    static const uint32_t starts[] = {0, 3, 20, 37, 54, 71, 74};
    for (uint32_t j = 0; j < 6; ++j)
        for (uint32_t i = starts[j]; i < starts[j + 1]; ++i)
            n64p_record_discovery(&rec, 2830 + j, i - starts[j], out[i], 0);
    n64p_finish(&rec);
}
