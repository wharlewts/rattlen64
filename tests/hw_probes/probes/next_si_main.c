/* SI transfer and acknowledgement checks. Use discovery on hardware. */
#include "../common/probe_common.h"

extern void probe_si(uint32_t out[61]);

#define IRQ 0x1000, 2, 0, 0
#define TAIL 0x13570003, 0x13570004, 0x13570005, 0x13570006, \
             0x13570007, 0x13570008, 0x13570009, 0x1357000a, \
             0x1357000b, 0x1357000c, 0x1357000d, 0x1357000e, 0x13570000

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[] = {
        0x53493031, 0, 0,
        IRQ, IRQ,
        0xff010300, 0x050002fe, 0x13570002, TAIL,
        0x1122, 0x3344,
        0xff010300, 0xa5a5a5fe, 0x13570001,
        IRQ, IRQ,
        0xff010401, 0, 0xfe570002, TAIL,
        0x1122, 0x3344,
        0xff010401, 0xa5a5a5a5, 0x13570001
    };
    static const uint32_t starts[] = {0, 3, 7, 11, 27, 29, 32, 36, 40, 56, 58, 61};
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-SI-SILENT";
#else
    const char *label = "NEXT-SI";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[61];
    for (uint32_t i = 0; i < 61; ++i) out[i] = 0xdeadbeef; /* timeout sentinel */
    probe_si(out);
    for (uint32_t group = 0; group < 11; ++group) {
        for (uint32_t i = starts[group]; i < starts[group + 1]; ++i) {
            if (n64p_record_expected(&rec, 1089 + group, i - starts[group],
                                     expected[i], out[i], 0xffffffffu, 0, 0)) return;
        }
        if (group == 5) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
