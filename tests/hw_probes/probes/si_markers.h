/* Only physical discovery mode can preserve a different predecessor.
 * XOR encodes both early SI_DRAM_ADDR reads losslessly. Warm comparison
 * expects the same-image marker left by the model primer. Cold expects 0.
 */
#include "../common/probe_common.h"

#if WITH_DMA
#define FIRST 1520
#define NAME "MARKDMA"
#define TAG 0x53494431
#define MARKER 0x0027a9c0
#define SERVICE 0x1000, 2, 0, 0, 0x1000, 2, 0, 0, \
                0xff010300, 0x050002fe, 0, 0, 0x1122, 0x3344
#define COUNT 36
#else
#define FIRST 1510
#define NAME "MARKER"
#define TAG 0x53494d31
#define MARKER 0x00275480
#define SERVICE 0, 0, 0, 0, 0, 0, 0, 0
#define COUNT 30
#endif

extern void probe_mark(uint32_t out[COUNT - 3]);

void marker_main(uint32_t entry_si, uint32_t reset_type,
                 uint32_t ram_bytes, uint32_t entry_addr) {
    static const uint32_t expected[] = {
        TAG, 0, 0, 0, 0, 0,
        0, 0, SERVICE,
        0x00271040, 0, 0, 0x0027b280, 0, 0, 0, 0,
        MARKER, 0, 0, MARKER, 0, 0
    };
    static const uint32_t starts[] = {0, 6, COUNT - 14, COUNT};
    _Static_assert(sizeof expected == COUNT * sizeof(uint32_t), "record count");
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = NAME "-SILENT";
#else
    const char *label = NAME;
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[COUNT];
    out[0] = TAG;
    out[1] = entry_si;
    out[2] = entry_addr;
    for (uint32_t i = 3; i < COUNT; ++i) out[i] = 0xdeadbeef;
    probe_mark(out + 3);
    if (reset_type == 1) {
        out[2] ^= MARKER;
        out[5] ^= MARKER;
    }
    for (uint32_t group = 0; group < 3; ++group) {
        for (uint32_t i = starts[group]; i < starts[group + 1]; ++i) {
            if (n64p_record_expected(&rec, FIRST + group, i - starts[group],
                                     expected[i], out[i], 0xffffffffu, 0, 0)) return;
        }
        if (group == 1) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
