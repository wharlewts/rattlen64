#include "../common/probe_common.h"

extern void probe_nested(uint32_t out[124]);

static uint32_t prediction(uint32_t id, uint32_t i) {
    static const uint32_t control[] = {0x4e455331, 0, 0x34000000, 0x80000000};
    static const uint32_t direct_epc[] = {0x80000aa4, 0x80000ab4, 0x80000aa4, 0x80000aa4};
    static const uint32_t addr[] = {
        0xa0200002, 0x00400034, 0x00400034, 0x00601040, 0xa0200002,
        0xa0200002, 0x00400034, 0x00400034, 0x00601040, 0x00601040
    };
    if (id == 1700) return control[i];
    uint32_t nested = id >= 1705;
    uint32_t epc = nested ? ((id & 1) ? 0x80000a88 : 0x80000a78) : direct_epc[id - 1701];
    uint32_t bd = (epc == 0x80000aa4 || epc == 0x80000a78) ? 0x80000000 : 0;
    if (i == 0) return nested + 1;
    if (i < 4 && !nested) return 0;
    if (i == 1) return 0x182;
    if (i == 2) return bd | 0x20;
    if (i == 3 || i == 6) return epc;
    if (i == 4) return (id == 1702 || id == 1703) ? 2 : 0x182;
    if (i == 5) return bd | (addr[id-1701] == 0xa0200002 ? 0x10 : 8);
    if (i == 7) return addr[id-1701];
    if (i == 8) return 0x34000000;
    if (i == 9) return 0x5abe;
    return i == 10 ? id : 0;
}

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-NESTED-SILENT";
#else
    const char *label = "NEXT-NESTED";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[124];
    for (uint32_t i = 0; i < 124; ++i) out[i] = 0;
    probe_nested(out);
    for (uint32_t i = 0; i < 124; ++i) {
        uint32_t id = i < 4 ? 1700 : 1701 + (i - 4) / 12;
        uint32_t index = i < 4 ? i : (i - 4) % 12;
        if (n64p_record_expected(&rec, id, index, prediction(id, index), out[i],
                                 0xffffffffu, 0, 0)) return;
        if (i == 51) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
