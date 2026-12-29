/* Expected model words. Probe order and held rows are in align_ip2.md. */
#include "../common/probe_common.h"
extern void probe_align(uint32_t out[121]);

#define STRINGIFY_INNER(x) #x
#define STRINGIFY(x) STRINGIFY_INNER(x)
#define LABEL "NEXT-ALIGN" STRINGIFY(ALIGN_PAD)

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
    const char *label = LABEL "-SILENT";
#else
    const char *label = LABEL;
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[121];
    for (uint32_t i = 0; i < 121; ++i) out[i] = 0xffffffffu;
    probe_align(out);
    for (uint32_t i = 0; i < 121; ++i) {
        uint32_t id = i ? 2640 + 20 * ALIGN_PAD + (i - 1) / 10 : 2652 + 20 * ALIGN_PAD;
        uint32_t index = i ? (i - 1) % 10 : 0;
        uint32_t word = i ? expected[schedule[(i - 1) % 40]] : 0x414c4e30u + ALIGN_PAD;
        if (n64p_record_expected(&rec, id, index, word, out[i],
                                 0xffffffffu, 0, 0)) return;
        if (i == 40) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
