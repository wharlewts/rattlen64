/* Discovery capture. No console timing assertion is embedded. */
#include "../common/probe_common.h"

extern void probe_pi_short(uint32_t dram, uint32_t len, uint32_t irq_first, uint32_t out[2]);

static const uint16_t offsets[] = {
    0x7c0, 0x7c2, 0x7c4, 0x7ce, 0x7d0, 0x7d2, 0x7d4, 0x7d6, 0x7d8, 0x7fe
};

__attribute__((section(".text.probe_main")))
void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    volatile uint32_t *const pi = (volatile uint32_t *)0xa4600000u;
    uint32_t words[60][2];
    /* Match the pinned Rasky domain-one settings. Do not change settings
       until PI is idle. The bounded kernel rejects busy/error independently. */
    if (!(pi[4] & 7)) {
        pi[5] = 0x40;
        pi[6] = 0x12;
        pi[7] = 7;
        pi[8] = 3;
    }
    for (uint32_t i = 0; i < 10; ++i)
        for (uint32_t len = 2; len <= 4; ++len)
            for (uint32_t order = 0; order < 2; ++order)
                probe_pi_short(0x00300000u + offsets[i], len - 1, order,
                               words[i * 6 + (len - 2) * 2 + order]);

    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "PI-SHORT-SILENT";
#else
    const char *label = "PI-SHORT";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    n64p_record_discovery(&rec, 5499, 0, 0x50495331u, 0);
    for (uint32_t i = 0; i < 60; ++i)
        for (uint32_t word = 0; word < 2; ++word)
            n64p_record_discovery(&rec, 5400 + i, word, words[i][word], 0);
    n64p_finish(&rec);
}
