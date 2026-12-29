/* Expected values apply to the emulator only. Measure before publishing. */
#include "../common/probe_common.h"

extern void probe_ip(uint32_t out[105]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[13] = {
        0, 0, 1, 1, 0x400, 0, 1, 0, 0, 0x400, 0, 0, 0
    };
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-IP-SILENT";
#else
    const char *label = "NEXT-IP";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[105];
    for (uint32_t i = 0; i < 105; ++i) out[i] = 0xffffffffu;
    probe_ip(out);
    for (uint32_t i = 0; i < 105; ++i) {
        uint32_t id = i ? 1100 + (i - 1) / 13 : 1120;
        uint32_t index = i ? (i - 1) % 13 : 0;
        uint32_t word = i ? expected[index] : 0x49503031u;
        if (n64p_record_expected(&rec, id, index, word, out[i],
                                 0xffffffffu, 0, 0)) return;
        if (i == 52) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
