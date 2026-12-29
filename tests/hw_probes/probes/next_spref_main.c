/* Expected model words. Probe order and held rows are in spref.md. */
#include "../common/probe_common.h"
extern void probe_spref(uint32_t out[128]);

enum { ACK, ASSERT_SP, DISABLE, ENABLE };
static const uint32_t expected[] = {0x01010202, 0x01000c03, 0x01010201, 0x00010c03};
static const uint8_t schedule[40] = {
    ACK, ASSERT_SP, ACK, ACK, ASSERT_SP, ASSERT_SP, ACK, ASSERT_SP, ASSERT_SP, ACK,
    ASSERT_SP, ASSERT_SP, DISABLE, ACK, ACK, ACK, ACK, ENABLE, ASSERT_SP, ASSERT_SP,
    ACK, ACK, ASSERT_SP, ASSERT_SP, ASSERT_SP, ASSERT_SP, ASSERT_SP, ACK, ACK, ACK,
    ASSERT_SP, ACK, ENABLE, ASSERT_SP, ACK, ACK, ASSERT_SP, DISABLE, ACK, ASSERT_SP
};

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "SP-REF-SILENT";
#else
    const char *label = "SP-REF";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[128];
    for (uint32_t i = 0; i < 128; ++i) out[i] = 0xffffffffu;
    probe_spref(out);
    const uint32_t first = 3100 + 20 * ((SPREF % 8) / 2);
    for (uint32_t i = 0; i < 8; ++i) {
        uint32_t word = i ? 0 : ((SPREF % 8) / 2 == 1 ? 0x53575031 : 0x52505431);
        uint32_t observed = i ? out[120 + i] : out[0];
#if SPREF >= 8
        /* Retain the cold primer's signature and resident words. */
        if (i && reset_type == 0) observed = 0;
#endif
        if (n64p_record_expected(&rec, first + 12, i, word, observed,
                                 0xffffffffu, 0, 0)) return;
    }
    for (uint32_t i = 0; i < 120; ++i) {
        uint32_t word = expected[schedule[i % 40]];
        if (n64p_record_expected(&rec, first + i / 10, i % 10, word, out[i + 1],
                                 0xffffffffu, 0, 0)) return;
        if (i == 39) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
