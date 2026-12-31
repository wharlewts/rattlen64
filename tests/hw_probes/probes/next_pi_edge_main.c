/* A PI-only or MI-only snapshot with independently bracketed MMIO read. */
#include "../common/probe_common.h"

extern uint32_t probe_pi_edge(uint32_t dram, uint32_t len, uint32_t deadline, uint32_t mi);

static const uint16_t offsets[] = {0x7c0, 0x7c2, 0x7d0, 0x7d6, 0x7fe, 0x7c2, 0x7c2};
static const uint8_t sizes[] = {3, 3, 3, 3, 3, 2, 4};

__attribute__((section(".text.probe_main")))
void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    volatile uint32_t *const pi = (volatile uint32_t *)0xa4600000u;
    uint32_t words[98];
    if (!(pi[4] & 7)) {
        pi[5] = 0x40;
        pi[6] = 0x12;
        pi[7] = 7;
        pi[8] = 3;
    }
    for (uint32_t cell = 0; cell < 7; ++cell)
        for (uint32_t gap = 0; gap < 7; ++gap)
            for (uint32_t mi = 0; mi < 2; ++mi)
                words[cell * 14 + gap * 2 + mi] =
                    probe_pi_edge(0x00300000u + offsets[cell], sizes[cell] - 1, 100 + 8 * gap, mi);

    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "PI-EDGE-SILENT";
#else
    const char *label = "PI-EDGE";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    n64p_record_discovery(&rec, 5799, 0, 0x50494531u, 0);
    for (uint32_t i = 0; i < 98; ++i)
        n64p_record_discovery(&rec, 5700 + i, 0, words[i], 0);
    n64p_finish(&rec);
}
