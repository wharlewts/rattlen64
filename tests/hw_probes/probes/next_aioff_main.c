/* Offline warm AI measurements. The first pass publishes no variable
 * observation words, keeping the primer CRC independent of read order. */
#include "../common/probe_common.h"

#if AIOFF >= 32
extern void probe_aioff(uint32_t out[124], uint32_t reset_type);
#else
extern void probe_aioff(uint32_t out[124]);
#endif

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "AI-OFF-SILENT";
#else
    const char *label = "AI-OFF";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 0u);
    uint32_t out[124];
    for (uint32_t i = 0; i < 124; ++i) out[i] = 0xffffffffu;
#if AIOFF >= 32
    probe_aioff(out, reset_type);
#else
    probe_aioff(out);
#endif
    for (uint32_t i = 0; i < 124; ++i) {
        uint32_t id = i < 4 ? 3480 : 3481 + (i - 4) / 5;
        uint32_t index = i < 4 ? i : (i - 4) % 5;
        uint32_t value = i != 0 && reset_type == 0 ? 0 : out[i];
        n64p_record_discovery(&rec, id, index, value, 0);
        if (i == 63) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
