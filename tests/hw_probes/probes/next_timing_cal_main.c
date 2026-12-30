/* Paired Cycle-Accurate Timing Calibration Probe Driver: next_timing_cal
 * (Case IDs 4999, 4900-4908 — 85 records total).
 *
 * MEASUREMENT ORDER:
 *   `probe_timing_cal(out)` executes FIRST in `probe_main` (pinned in
 *   `.text.probe_main` right after `.text.probe_asm`), BEFORE `n64p_init()`
 *   or `vi_screen_init()`. Combined with fixed `.bss = 0x80010000`, normal
 *   and silent builds use the same linked assembly before initializing the
 *   observer. Earlier state and timing can still differ between captures.
 *
 * Guest expectations match `rattlen64 --pipeline` baseline (updated after first
 * build); observe mode (`-DN64P_OBSERVE`) records all 85 measured words without
 * fail-fast for physical N64 & 4-emulator comparison.
 */
#include "../common/probe_common.h"

#define NUM_RECORDS 85u

extern void probe_timing_cal(uint32_t out[NUM_RECORDS]);

/* Place probe_main in .text.probe_main right after .text.probe_asm so
 * entry & call to probe_timing_cal are at identical addresses in normal/silent. */
__attribute__((section(".text.probe_main")))
void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    uint32_t out[NUM_RECORDS];
    for (uint32_t i = 0u; i < NUM_RECORDS; ++i) {
        out[i] = 0xFFFFFFFFu;
    }

    /* Execute entire pinned timing calibration kernel BEFORE touching VI/N64P */
    probe_timing_cal(out);

    static const uint32_t expected[NUM_RECORDS] = {
        /* 4999 ( 1): Preflight magic "TC01" */
        0x54433031u,

        /* 4900 (12): Posted-write drain (overlap vs wait) & SysAD write buffer */
        0x000003A1u, 0x000003A1u, 0x000003A1u, 0x000003A1u,
        0x000003A1u, 0x000003A1u, 0x000003A1u, 0x000003A1u,
        0x000004E1u, 0x00000161u, 0x00000161u, 0x00000501u,

        /* 4901 (10): Lane-specific (even/odd/64b/zero) & RDRAM row/bank/VI/refresh */
        0x0000047Fu, 0x0000047Fu, 0x0000047Fu, 0x0000049Du,
        0x0000047Fu, 0x0000046Du, 0x0000044Fu, 0x0000051Du,
        0x0000047Fu, 0x0000091Bu,

        /* 4902 (10): Cache hit/miss, dirty writeback, CACHE ops & I-cache refill */
        0x00000101u, 0x00000101u, 0x000005BFu, 0x0000058Du,
        0x0000058Du, 0x00000121u, 0x00000121u, 0x00000161u,
        0x000006FEu, 0x00000102u,

        /* 4903 (10): VR4300i integer pipeline & multiply/divide interlocks */
        0x000000E1u, 0x000000C1u, 0x000000A1u, 0x00000121u,
        0x00000181u, 0x00000521u, 0x00000921u, 0x000001A1u,
        0x000000A1u, 0x000000C1u,

        /* 4904 (10): VR4300i COP1 FPU pipeline & interlocks */
        0x000000C1u, 0x00000101u, 0x000000A1u, 0x00000161u,
        0x00000401u, 0x00000401u, 0x000007A1u, 0x000007A1u,
        0x000000A1u, 0x000000A1u,

        /* 4905 ( 8): Bus & MMIO read/write latencies */
        0x00001A41u, 0x00002D01u, 0x00000081u, 0x00000081u,
        0x00000081u, 0x00000081u, 0x00000081u, 0x00000331u,

        /* 4906 ( 8): DMA engine latencies (PI, SP, SI) */
        0x0000027Fu, 0x000023A6u, 0x00008E7Eu, 0x00000061u,
        0x00000061u, 0x00000061u, 0x00000C05u, 0x00002BF6u,

        /* 4907 ( 8): Direct PIF, DPC_CLOCK/Count ratio & Tandem CPU+DMA */
        0x00001749u, 0x0000194Bu, 0x00000AAEu, 0x00000801u,
        0x00000201u, 0x0000024Fu, 0x00000231u, 0x00000201u,

        /* 4908 ( 8): COP0/Cycle visibility & unpinned timing edge cases */
        0x000000E1u, 0x0D1F1E1Du, 0x00010003u, 0x001B0000u,
        0x00000000u, 0x00000000u, 0x0000000Cu, 0x00001122u,
    };
    static const uint32_t starts[11] = {
        0u, 1u, 13u, 23u, 33u, 43u, 53u, 61u, 69u, 77u, 85u
    };

    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-TIMING-CAL-SILENT";
#else
    const char *label = "NEXT-TIMING-CAL";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);

    for (uint32_t g = 0u; g < 10u; ++g) {
        uint32_t cid = g ? (4899u + g) : 4999u;
        for (uint32_t i = starts[g]; i < starts[g + 1u]; ++i) {
            if (n64p_record_expected(&rec, cid, i - starts[g],
                                     expected[i], out[i], 0xFFFFFFFFu, 0u, 0u)) {
                return;
            }
        }
        if (g == 4u) {
            n64p_checkpoint(&rec);
        }
    }
    n64p_finish(&rec);
}
