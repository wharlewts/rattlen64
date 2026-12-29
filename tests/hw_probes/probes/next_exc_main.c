#include "../common/probe_common.h"

extern void probe_exc(uint32_t out[123]);

/* Entry count, vector, Cause, Status, EPC in range, BadVAddr where
 * defined, SP on entry, exit Status, SP, MI mask, IP2, load destination. */
static const uint32_t expected[10][12] = {
    {1,1,0x400,0x403,1,0,1,0x401,0,1,0,0x5abe},
    {0,0,0,0,0,0,0,0x401,1,0,0,0x5abe},
    {0,0,0,0,0,0,0,1,1,1,0x400,0x5abe},
    {0,0,0,0,0,0,0,0x400,1,1,0x400,0x5abe},
    {1,1,0x10,2,1,0xa0200002,0,0,0,0,0,0x5abe},
    {1,1,0x80000010,2,1,0xa0200002,0,0,0,0,0,0x5abe},
    {1,1,0x20,2,1,0,0,0,0,0,0,0x5abe},
    {1,1,0x80000020,2,1,0,0,0,0,0,0,0x5abe},
    {1,2,8,2,1,0x00400000,0,0,0,0,0,0xcafe},
    {1,1,8,2,1,0x00400000,0,0,0,0,0,0x5abe},
};

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-EXC-SILENT";
#else
    const char *label = "NEXT-EXC";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[123];
    for (uint32_t i = 0; i < 123; ++i) out[i] = 0;
    probe_exc(out);
    for (uint32_t i = 0; i < 123; ++i) {
        uint32_t id = i < 3 ? 1200 : 1201 + (i - 3) / 12;
        uint32_t index = i < 3 ? i : (i - 3) % 12;
        uint32_t word = i < 3 ? (i ? 0 : 0x45583031u) : expected[id - 1201][index];
        if (n64p_record_expected(&rec, id, index, word, out[i],
                                 0xffffffffu, 0, 0)) return;
        if (i == 50) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
