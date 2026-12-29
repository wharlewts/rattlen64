/* Emulator only. The last observation per case is the linked trigger PC. */
#include "../common/probe_common.h"

extern void probe_join(uint32_t out[121]);

#define DIRTY 0x89abcdefu
#define FIRST 0x55667788u
#define SECOND 0x99aabbccu
#define GUARD 0x7777u
#define BANK(OLD, BYTE, LEFT, PC) \
    DIRTY, OLD, OLD, DIRTY, DIRTY, PC + 0x118, \
    OLD, OLD, FIRST, FIRST, FIRST, PC + 0x1ac, \
    DIRTY, FIRST, GUARD, DIRTY, GUARD, PC + 0x23c, \
    OLD, FIRST, SECOND, OLD, DIRTY, PC + 0x2d0, \
    DIRTY, FIRST, FIRST, FIRST, SECOND, PC + 0x368, \
    OLD, DIRTY, OLD, DIRTY, FIRST, PC + 0x40c, \
    OLD, BYTE, 0xcdef, LEFT, 0xcdef7777, PC + 0x46c, \
    GUARD, FIRST, SECOND, OLD, GUARD, PC + 0x4e0, \
    GUARD, FIRST, DIRTY, FIRST, SECOND, PC + 0x578, \
    DIRTY, DIRTY, GUARD, FIRST, SECOND, PC + 0x624

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[] = {
        0x4a4f494e,
        BANK(0x13579bdf, 0xef579bdf, 0x135789ab, 0x80000690),
        BANK(0x2468ace0, 0xef68ace0, 0x246889ab, 0x80000c88)
    };
    _Static_assert(sizeof(expected) == 121 * sizeof(uint32_t), "join record count");
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-JOIN-SILENT";
#else
    const char *label = "NEXT-JOIN";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[121];
    for (uint32_t i = 0; i < 121; ++i) out[i] = 0xffffffffu;
    probe_join(out);
    for (uint32_t i = 0; i < 121; ++i) {
        uint32_t id = i ? 1060 + (i - 1) / 6 : 1088;
        uint32_t index = i ? (i - 1) % 6 : 0;
        if (n64p_record_expected(&rec, id, index, expected[i], out[i],
                                 0xffffffffu, 0, 0)) return;
        if (i == 60) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
