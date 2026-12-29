/* Dedicated discovery transport. Measurements stay in aux, detail is zero. */
#include "../common/probe_common.h"

extern void probe_drain(uint32_t out[98]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
    n64p_init(&rec, "NEXT-DRAIN", reset_type, ram_bytes, 1u);
    uint32_t out[98];
    for (uint32_t i = 0; i < 98; ++i) out[i] = 0xffffffffu;
    if (ram_bytes == (8u << 20)) probe_drain(out);
    n64p_record_discovery(&rec, 2888, 0, out[0], 0);
    n64p_record_discovery(&rec, 2888, 1, out[1], 0);
    /* Kernel interleaves control/write pairs. Emit grouped keys in ABI order. */
    for (uint32_t kind = 0; kind < 4; ++kind) {
        for (uint32_t i = 0; i < 24; ++i)
            n64p_record_discovery(&rec, 2880 + kind, i, out[2 + 4*i + kind], 0);
        if (kind == 1) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
