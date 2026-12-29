#include "../common/probe_common.h"

extern void probe_fifo(uint32_t out[16]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[] = {
        0, 0, 0, 0x40000000, 0x40000000, 0xc0000001, 0xc0000001, 0,
        0x40000000, 1, 4, 0, 0, 0, 0, 0
    };
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *name = "NEXT-FIFO-SILENT";
#else
    const char *name = "NEXT-FIFO";
#endif
    n64p_init(&rec, name, reset_type, ram_bytes, 1);
    uint32_t out[16];
    probe_fifo(out);
    for (uint32_t i = 0; i < 16; ++i) {
        uint32_t base = i < 2 ? 0 : (i < 8 ? 2 : i & ~3u);
        uint32_t id = i < 2 ? 1126 : (i < 8 ? 1250 : 1249 + i / 4);
        if (n64p_record_expected(&rec, id, i - base, expected[i], out[i],
                                 0xffffffffu, 0, 0)) return;
        if (i == 7) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
