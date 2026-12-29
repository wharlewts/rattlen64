/* Model words. Physical IP2 latency is UNPINNED. */
#include "../common/probe_common.h"

#if HOLDOUT
#define KERNEL probe_predict
#define FIRST 1420u
#define MAGIC 0x50524431u
#define NAME "NEXT-PREDICT"
static const uint32_t words[] = {
    0x01010201, 0x00010c03, 0x01010202, 0x01000c03,
    0x20200201, 0x00200c41, 0x00200001, 0x20200e41,
};
#else
#define KERNEL probe_edges
#define FIRST 1410u
#define MAGIC 0x45444731u
#define NAME "NEXT-EDGES"
static const uint32_t words[] = {
    0x01010201, 0x00010c03, 0x01010202, 0x01000c03,
    0x00010001, 0x01010e03, 0x01000002, 0x01010e03,
    0x00010000, 0x00000001,
};
#endif

enum { ROWS = 2 * sizeof(words) / sizeof(words[0]), COUNT = 1 + 6 * ROWS };
extern void KERNEL(uint32_t out[COUNT]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = NAME "-SILENT";
#else
    const char *label = NAME;
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[COUNT];
    for (uint32_t i = 0; i < COUNT; ++i) out[i] = 0xffffffffu;
    KERNEL(out);
    for (uint32_t i = 0; i < COUNT; ++i) {
        uint32_t id = i ? FIRST + (i - 1) / ROWS : FIRST + 6;
        uint32_t index = i ? (i - 1) % ROWS : 0;
        uint32_t word = i ? words[index / 2] : MAGIC;
        if (n64p_record_expected(&rec, id, index, word, out[i],
                                 0xffffffffu, 0, 0)) return;
        if (i == 3 * ROWS) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
