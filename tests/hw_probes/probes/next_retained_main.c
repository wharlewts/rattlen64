/* Run in discovery mode on hardware. Predictions describe the default
 * synthetic neutral controller, no accessory, and a clean SI status. */
#include "../common/probe_common.h"

extern void probe_retained(uint32_t out[66]);

#define IRQ 0x1000, 2, 0, 0
#define INFO IRQ, IRQ, 0xff010300, 0x050002fe, 0, 0, 0x1122, 0x3344
#define READ_PAD IRQ, IRQ, 0xff010401, 0, 0xfe000000, 0, 0x1122, 0x3344

void retained_main(uint32_t entry_si, uint32_t reset_type,
                   uint32_t ram_bytes, uint32_t entry_mi) {
    static const uint32_t expected[] = {
        0x53495231, 0, 0, 0, 0, 0, 0, 0, 0,
        INFO, READ_PAD, INFO, READ_PAD, 0, 0, 0, 0
    };
    static const uint32_t starts[] = {0, 9, 23, 37, 51, 65, 69};
    _Static_assert(sizeof expected == 69 * sizeof(uint32_t), "record count");
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "RETAINED-SILENT";
#else
    const char *label = "RETAINED";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[69];
    out[0] = 0x53495231;
    out[1] = entry_si;
    out[2] = entry_mi;
    for (uint32_t i = 3; i < 69; ++i) out[i] = 0xdeadbeef;
    probe_retained(out + 3);
    for (uint32_t group = 0; group < 6; ++group) {
        for (uint32_t i = starts[group]; i < starts[group + 1]; ++i) {
            if (n64p_record_expected(&rec, 1500 + group, i - starts[group],
                                     expected[i], out[i], 0xffffffffu, 0, 0)) return;
        }
        if (group == 2) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
