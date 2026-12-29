/* All measured COP0 and memory operations precede publication. */
#include "../common/probe_common.h"

extern void probe_cpu(uint32_t out[45]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t counts[] = {1, 4, 4, 7, 4, 3, 4, 4, 4, 6, 4};
    static const uint32_t expected[] = {
        0x43505531,
        31, 31, 31, 0,
        0, 31, 32, 63,
        0, 0x6000, 0x1e000, 0x7e000, 0x1fe000, 0x7fe000, 0x1ffe000,
        0, 0x55, 0xaa, 0xff,
        0x0abcdec0, 0, 0,
        0x55555555, 0xaaaaaaaa, 0xffffffff, 0,
        0, 0x8000, 0x400, 0,
        0x89abcdef, 1, 0x89abcdf0, 0x24680,
        0x12345678, 0xffffffff, 1, 0x12345679, 0, 0x24681,
        0x100, 0x200, 0x300, 0
    };
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-CPU-SILENT";
#else
    const char *label = "NEXT-CPU";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[45];
    probe_cpu(out);
    uint32_t pos = 0;
    for (uint32_t group = 0; group < 11; ++group) {
        const uint32_t id = group ? 1139 + group : 1122;
        for (uint32_t i = 0; i < counts[group]; ++i) {
            if (n64p_record_expected(&rec, id, i, expected[pos], out[pos],
                                     0xffffffffu, 0, 0)) return;
            ++pos;
        }
        if (group < 10) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
