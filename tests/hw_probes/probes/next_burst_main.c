/* Independent model predictions. Use discovery for physical PI results. */
#include "../common/probe_common.h"

extern void probe_burst(uint32_t out[121]);
#define G 0xa5a5a5a5u
#define ROW(a,b,c,d,e) 0, 16, G, a, b, c, d, e, G, G, G, 0

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[] = {
        0x42525331u,
        ROW(0xcaa5a5a5, G, G, G, G),
        ROW(0xbabe1337, 0xc0de0ba5, G, G, G),
        ROW(0x1337c0de, 0x0badf00d, 0xfaa5a5a5, G, G),
        ROW(0xa5a5cafe, 0xbabe1337, G, G, G),
        ROW(G, 0xcafebabe, G, G, G),
        ROW(G, 0xa5a5cafe, G, G, G),
        ROW(0xcafebabe, 0x1337c0de, 0x0badf00d, 0xfaceb00c, G),
        ROW(0xa5a5cafe, 0xbabea5a5, 0xc0de0bad, 0xf00da5a5, G),
        ROW(G, G, 0x1337c0de, 0x0badf00d, G),
        ROW(G, G, 0xbabe1337, 0xc0de0bad, 0xf00da5a5),
    };
    _Static_assert(sizeof(expected) == 121 * sizeof(uint32_t), "burst record count");
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-BURST-SILENT";
#else
    const char *label = "NEXT-BURST";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[121];
    for (uint32_t i = 0; i < 121; ++i) out[i] = 0xffffffffu;
    probe_burst(out);
    for (uint32_t i = 0; i < 121; ++i) {
        uint32_t id = i ? 1230 + (i - 1) / 12 : 1240;
        uint32_t index = i ? (i - 1) % 12 : 0;
        if (n64p_record_expected(&rec, id, index, expected[i], out[i],
                                 0xffffffffu, 0, 0)) return;
        if (i == 60) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
