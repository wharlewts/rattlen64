/* Simultaneous set/clear predictions, see docs/validation/github-interrupts.md.
 * Test the late state only. Neither record transport controls the measured gap. */
#include "../common/probe_common.h"
extern void probe_conflict(uint32_t out[117]);

static uint32_t expected(uint32_t id, uint32_t index) {
    if (id == 1912) return 0x43464c31;
    static const uint32_t packed[] = {0, 0x40, 1, 0xc1};
    uint32_t initial = (id - 1900) & 3;
    uint32_t mi = id < 1904 ? index / 4 : id < 1908 ? 1 + index / 3 : 3;
    uint32_t sp = id < 1904 ? index % 4 : id < 1908 ? 1 + index % 3 : 3;
    uint32_t mask = (initial >> 1);
    uint32_t pending = initial & 1;
    if (mi == 1 || mi == 2) mask = (mi == 2);
    if (sp == 1 || sp == 2) pending = (sp == 2);
    uint32_t after = packed[mask * 2 + pending];
    uint32_t gates = id < 1908 ? 0 : 2 + (index & 1) + 2 * (index & 2);
    return packed[initial] | (after * 0x10100u) | (gates << 24);
}

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-CONFLICT-SILENT";
#else
    const char *label = "NEXT-CONFLICT";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[117];
    for (uint32_t i = 0; i < 117; ++i) out[i] = 0xffffffffu;
    probe_conflict(out);
    for (uint32_t i = 0; i < 117; ++i) {
        uint32_t base = i < 65 ? 1 : i < 101 ? 65 : 101;
        uint32_t count = i < 65 ? 16 : i < 101 ? 9 : 4;
        uint32_t first = i < 65 ? 1900 : i < 101 ? 1904 : 1908;
        uint32_t id = i ? first + (i - base) / count : 1912;
        uint32_t index = i ? (i - base) % count : 0;
        if (n64p_record_expected(&rec, id, index, expected(id, index), out[i],
                                 0xffffffffu, 0, 0)) return;
        if (i == 64) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
