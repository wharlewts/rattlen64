/* Report only after all four RDP lists and the idle controls finish. */
#include "../common/probe_common.h"

extern void probe_fill(uint32_t out[123]);

#define FOUR(i) (i), (i)+1, (i)+2, (i)+3
#define ROW32(i) FOUR(i), FOUR(i+4)
#define PIX16 0xf80107c1u
#define PIX32 0x12ab34ffu
#define STATUS(x) 0, 2+(x), 0, 32, (x), 0
#define PAIR(x) \
    STATUS(x), FOUR(0x6000), 0x6004, 0x6005, PIX16, PIX16, \
    0x6008, 0x6009, PIX16, PIX16, FOUR(0x600c), \
    STATUS(x), ROW32(0x6000), PIX32, PIX32, PIX32, PIX32, FOUR(0x600c), \
    PIX32, PIX32, PIX32, PIX32, FOUR(0x6014), ROW32(0x6018)

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[] = {0x464c3031, PAIR(0), PAIR(1), 4, 0};
    static const uint32_t starts[] = {0, 1, 7, 23, 29, 61, 67, 83, 89, 121, 122, 123};
    _Static_assert(sizeof(expected) == 123 * sizeof(uint32_t), "fill record count");
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-FILL-SILENT";
#else
    const char *label = "NEXT-FILL";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[123];
    for (uint32_t i = 0; i < 123; ++i) out[i] = 0xffffffffu;
    probe_fill(out);
    for (uint32_t group = 0; group < 11; ++group) {
        uint32_t id = group ? 1169 + group : 1125;
        for (uint32_t i = starts[group]; i < starts[group+1]; ++i) {
            if (n64p_record_expected(&rec, id, i - starts[group],
                                     expected[i], out[i], 0xffffffffu, 0, 0)) return;
        }
        if (group == 4) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
