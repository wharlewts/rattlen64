/* No DMA is triggered. An acknowledged PI IRQ and idle status are
 * required before measuring this held-out MMIO panel. */
#include "../common/probe_common.h"

extern uint32_t probe_pi_idle(uint32_t addr, uint32_t mask);

static const uint32_t addresses[] = {0xa4600010u, 0xa4300008u, 0xa4600014u, 0xa430000cu, 0};
static const uint32_t masks[] = {7, 16, 255, 63, 0};

__attribute__((section(".text.probe_main")))
void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    volatile uint32_t *const pi_status = (volatile uint32_t *)0xa4600010u;
    volatile uint32_t *const mi_intr = (volatile uint32_t *)0xa4300008u;
    uint32_t words[30];
    if (!(*pi_status & 7))
        *pi_status = 2;
    uint32_t ready = !(*pi_status & 7) && !(*mi_intr & 16);
    for (uint32_t repeat = 0; repeat < 6; ++repeat)
        for (uint32_t cell = 0; cell < 5; ++cell)
            words[repeat * 5 + cell] = ready ? probe_pi_idle(addresses[cell], masks[cell]) : 0xffffffffu;

    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "PI-IDLE-SILENT";
#else
    const char *label = "PI-IDLE";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    n64p_record_discovery(&rec, 5899, 0, 0x50494931u, 0);
    for (uint32_t i = 0; i < 30; ++i)
        n64p_record_discovery(&rec, 5800 + i, 0, words[i], 0);
    n64p_finish(&rec);
}
