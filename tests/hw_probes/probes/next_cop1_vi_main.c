/* Discovery only. No timing prediction is asserted by the guest. */
#include "../common/probe_common.h"

#ifdef COP1_VI_EXTENDED
#define WORDS 22u
#define PROBE probe_cop1_vi_extended
#define LABEL "NEXT-COP1-VI-EXTENDED"
#else
#define WORDS 16u
#define PROBE probe_cop1_vi
#define LABEL "NEXT-COP1-VI"
#endif
extern void PROBE(uint32_t words[WORDS]);

__attribute__((section(".text.probe_main")))
void probe_main(uint32_t status, uint32_t reset, uint32_t ram) {
    (void)status;
    uint32_t words[WORDS];
    PROBE(words);

    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = LABEL "-SILENT";
#else
    const char *label = LABEL;
#endif
    n64p_init(&rec, label, reset, ram, 0);
    n64p_record_discovery(&rec, 5560u, 0u, 0x43563130u, 0x43563130u); /* CV10 */
    for (uint32_t i = 0; i < WORDS; ++i) {
        n64p_record_discovery(&rec, 5561u, i, words[i], 0);
    }
    n64p_finish(&rec);
}
