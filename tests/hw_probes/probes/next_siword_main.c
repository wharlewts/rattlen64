/* Compare every address read bit, including bits 24 through 31. */
#include "../common/probe_common.h"

extern void probe_siword(uint32_t out[119]);

#define TWO(address) address, address
#define FOUR(address) TWO(address), TWO(address)
#define EIGHT(address) FOUR(address), FOUR(address)
#define TWENTY(address) EIGHT(address), EIGHT(address), FOUR(address)
#define MARK TWO(0x00275480)

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[] = {
        0x53495731, 0, 0, 0, 0,
        MARK, EIGHT(0x002b32c0), EIGHT(0x002b32c4), MARK, 0, 0,
        MARK, EIGHT(0x006b32cc), EIGHT(0x006b32c8), MARK, 0, 0,
        MARK, TWO(0x0030fff8), TWO(0x0070fffc), TWO(0x00310000), TWO(0x00710004),
        TWO(0x00310004), TWO(0x00710000), TWO(0x0030fffc), TWO(0x0070fff8), MARK, 0, 0,
        TWENTY(0x002c3ffc), 0, 0,
        TWENTY(0x006c4000), 0, 0,
        MARK, 0, 0
    };
    static const uint32_t starts[] = {0, 5, 27, 49, 71, 93, 115, 119};
    _Static_assert(sizeof expected == 119 * sizeof(uint32_t), "record count");
#ifdef SILENT_BUILD
    const char *label = "SIWORD-SILENT";
#else
    const char *label = "SIWORD";
#endif
    N64PRecorder rec;
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[119];
    for (uint32_t i = 0; i < 119; ++i) out[i] = 0xdeadbeef;
    if (ram_bytes == 0x00800000u) probe_siword(out);
    for (uint32_t group = 0; group < 7; ++group) {
        for (uint32_t i = starts[group]; i < starts[group + 1]; ++i) {
            if (n64p_record_expected(&rec, 2050 + group, i - starts[group],
                                     expected[i], out[i], 0xffffffffu, 0, 0)) return;
        }
        if (group == 2) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
