/* Resident IP2 tests. See docs/validation/ip2-post-predictions.md. */
#include "../common/probe_common.h"

#if SLED
#define KERNEL probe_sled
#define FIRST 1840u
#define MAGIC 0x534c4431u
#define NAME "NEXT-SLED"
#else
#define KERNEL probe_post
#define FIRST 1800u
#define MAGIC 0x504f5331u
#define NAME "NEXT-POST"
#endif

static const uint32_t words[] = {0x01010201, 0x00010c03, 0x01010202, 0x01000c03};
extern void KERNEL(uint32_t out[121]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = NAME "-SILENT";
#else
    const char *label = NAME;
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[121];
    for (uint32_t i = 0; i < 121; ++i) out[i] = 0xffffffffu;
    KERNEL(out);
    for (uint32_t i = 0; i < 121; ++i) {
        uint32_t id = i ? FIRST + (i - 1) / 4 : FIRST + 30;
        uint32_t index = i ? (i - 1) % 4 : 0;
        uint32_t word = i ? words[index] : MAGIC;
        if (n64p_record_expected(&rec, id, index, word, out[i],
                                 0xffffffffu, 0, 0)) return;
        if (i == 60) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
