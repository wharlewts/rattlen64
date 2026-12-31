/* Measure iteration totals and elapsed Count in the original VI field window. */
#include "../common/probe_common.h"

#define REPETITIONS 2u
#define CASES 3u
#ifdef VI_FIELD_GEOMETRY
#define ARMS 3u
#define LABEL "NEXT-VI-FIELD-TIMING-GEOMETRY"
#define MAGIC 0x56465432u /* VFT2 */
#else
#define ARMS 2u
#define LABEL "NEXT-VI-FIELD-TIMING"
#define MAGIC 0x56465431u /* VFT1 */
#endif
#define WORDS (ARMS * REPETITIONS * CASES * 2u)
#define VI ((volatile uint32_t *)0xA4400000u)

extern void probe_vi_field_timing(uint32_t words[2], uint32_t operation);

static void configure_vi(void) {
    VI[0] = 0x243;
    VI[1] = 0x00100000;
    VI[2] = 640;
    VI[3] = 512;
    VI[4] = 0;
    VI[5] = 0x03E52239;
    VI[6] = 525;
    VI[7] = 3093;
    VI[8] = 0x0C150C15;
    VI[9] = 0x006C02EC;
    VI[10] = 0x002501FF;
    VI[11] = 0x000E0204;
    VI[12] = 1024;
    VI[13] = 2048;
}

static int observed_window(void) {
    unsigned reached_zero = 0;
    for (unsigned attempts = 0; attempts < 180000; ++attempts) {
        uint32_t line = VI[4];
        reached_zero |= line == 0;
        if (reached_zero && line == 512) {
            return 1;
        }
    }
    return 0;
}

__attribute__((section(".text.probe_main")))
void probe_main(uint32_t status, uint32_t reset, uint32_t ram) {
    (void)status;
    uint32_t words[WORDS];
    configure_vi();
    for (unsigned arm = 0; arm < ARMS; ++arm) {
#ifdef VI_FIELD_GEOMETRY
        /* V_VIDEO start == end for the fetch-band contrast. */
        VI[10] = arm == 1 ? 0x00250025 : 0x002501FF;
        VI[7] = arm == 2 ? 3101 : 3093;
        VI[8] = arm == 2 ? 0x0C1D0C1D : 0x0C150C15;
#else
        /* Preserve serrate and the remaining control bits in the blank arm. */
        VI[0] = arm ? 0x240 : 0x243;
#endif
        if (!observed_window()) {
            volatile uint32_t *skipped = words + arm * REPETITIONS * CASES * 2;
            for (unsigned index = 0; index < REPETITIONS * CASES * 2; ++index) {
                skipped[index] = 0;
            }
            continue;
        }
        for (unsigned repetition = 0; repetition < REPETITIONS; ++repetition) {
            for (unsigned operation = 0; operation < CASES; ++operation) {
                unsigned index = ((arm * REPETITIONS + repetition) * CASES + operation) * 2;
                probe_vi_field_timing(words + index, operation);
            }
        }
    }
    VI[0] = 0;

    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = LABEL "-SILENT";
#else
    const char *label = LABEL;
#endif
    n64p_init(&rec, label, reset, ram, 0);
    n64p_record_discovery(&rec, 5570u, 0u, MAGIC, MAGIC);
    for (uint32_t index = 0; index < WORDS; ++index) {
        n64p_record_discovery(&rec, 5571u, index, words[index], 0);
    }
    n64p_finish(&rec);
}
