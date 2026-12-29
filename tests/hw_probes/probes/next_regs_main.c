/* Cold synthetic SP register suite. Publish only after the assembly returns. */
#include "../common/probe_common.h"

extern void probe_regs(uint32_t out[75]);

#define SIGNAL(bit) (1 | (bit)), (1 | (bit)), 1, 1, 0x7f81, \
                    (0x7f81 ^ (bit)), (0x7f81 ^ (bit)), 1

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[] = {
        0x52454731, 1, 0,
        SIGNAL(0x80), SIGNAL(0x100), SIGNAL(0x200), SIGNAL(0x400),
        SIGNAL(0x800), SIGNAL(0x1000), SIGNAL(0x2000), SIGNAL(0x4000),
        0x61, 0x7fe1, 0x5561, 0x2ae1,
        0x2ae1, 0x61, 1, 0
    };
    static const uint32_t starts[] = {0, 3, 11, 19, 27, 35, 43, 51, 59, 67, 71, 75};
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-REGS-SILENT";
#else
    const char *label = "NEXT-REGS";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[75];
    for (uint32_t i = 0; i < 75; ++i) out[i] = 0xffffffffu;
    probe_regs(out);
    for (uint32_t group = 0; group < 11; ++group) {
        uint32_t id = group ? 1129 + group : 1121;
        for (uint32_t i = starts[group]; i < starts[group + 1]; ++i) {
            if (n64p_record_expected(&rec, id, i - starts[group], expected[i],
                                     out[i], 0xffffffffu, 0, 0)) return;
        }
        if (group == 4 || group == 8) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
