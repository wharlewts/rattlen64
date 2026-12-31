/* Replay the pinned rectangle and triangle after relocating the framebuffer. */
#include "../common/probe_common.h"
#define IO(addr) (*(volatile uint32_t *)(addr))
#include "commands.h"
static uint32_t results[3][4];
static void trial(unsigned index, const uint32_t *commands, unsigned count) {
    /* KSEG1 framebuffer and SP DMEM command window. */
    volatile uint32_t *fb = (volatile uint32_t *)0xa0200000;
    volatile uint32_t *sp = (volatile uint32_t *)0xa4000800;
    const unsigned words = 320 * 200 / 2;
    for (unsigned i = 0; i < words; ++i) fb[i] = 0;
    fb[words] = 0x52345021;
    for (unsigned i = 0; i < count; ++i) sp[i] = commands[i];
    IO(0xa4300000) = 0x0800;  /* Clear the previous DP interrupt. */
    IO(0xa410000c) = 0x15;   /* Clear XBUS, freeze and flush. */
    IO(0xa410000c) = 0x02;   /* Select the SP DMEM bus. */
    IO(0xa4100000) = 0x800;
    IO(0xa4100004) = 0x800 + count * 4;
    unsigned i;
    for (i = 0; i < 1000000; ++i) if (IO(0xa4300008) & 0x20) break;
    uint32_t hash = 2166136261u;
    uint32_t nonzero = 0;
    for (unsigned j = 0; j < words; ++j) {
        uint32_t w = fb[j];
        if (w) ++nonzero;
        hash = (hash ^ w) * 16777619u;
    }
    results[index][0] = i != 1000000;
    results[index][1] = IO(0xa4100008);
    results[index][2] = hash;
    results[index][3] = nonzero | (fb[words] == 0x52345021 ? 0x80000000 : 0);
}

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void) boot_status;
    N64PRecorder rec;
    n64p_init(&rec, "NEXT-RDP-REFERENCE", reset_type, ram_bytes, 1u);
    trial(0, rect, sizeof(rect) / 4);
    trial(1, triangle, sizeof(triangle) / 4);
    trial(2, control, sizeof(control) / 4);
    for (unsigned i = 0; i < 3; ++i) {
        n64p_record_discovery(&rec, 5700 + i, 0, results[i][0], results[i][1]);
        n64p_record_discovery(&rec, 5700 + i, 1, results[i][2], results[i][3]);
    }
    n64p_finish(&rec);
}
