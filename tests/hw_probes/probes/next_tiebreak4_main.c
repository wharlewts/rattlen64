/* Paired Wave-3 silicon tie-breaker probe driver: next_tiebreak4 (Case IDs 4799, 4700-4711).
 * All observations precede the first checkpoint.
 * Guest expectations match current rattlen64 baseline; observe mode records all
 * 99 words cleanly without fail-fast for physical N64 & 4-emulator comparison.
 */
#include "../common/probe_common.h"

extern void probe_tiebreak4(uint32_t out[99]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[99] = {
        /* 4799 ( 1): Preflight magic "TB04" */
        0x54423034u,

        /* 4700 (10): Exact a-a small-exponent cancellation (SUB.S/SUB.D, FS=1) */
        0x0100300Cu, 0x00800000u, 0x0100300Eu, 0x80800000u, 0x00000080u,
        0x01000002u, 0x0100300Cu, 0x00100000u, 0x80100000u, 0x01000002u,

        /* 4701 ( 8): Dual-exception (O|I) FPE trap Flags non-leak (+ BD=1) */
        0x01005240u, 0x010050C0u, 0x01005200u, 0x01005080u,
        0x01005200u, 0x01005200u, 0x1C0F0001u, 0x01005200u,

        /* 4702 ( 8): IEEE-754 tininess before vs after rounding (FS=1/0) */
        0x00000000u, 0x0100300Cu, 0x80000000u, 0x00000000u,
        0x0100300Cu, 0x00000000u, 0x0100300Cu, 0x100FDEADu,

        /* 4703 ( 8): CVT.W.D / TRUNC.W.D / ROUND.W.D / CEIL.W.D at -2^31 - frac */
        0x80000000u, 0x01001004u, 0x80000000u, 0x01001004u,
        0x80000000u, 0x01001004u, 0x80000000u, 0x01001004u,

        /* 4704 ( 6): BC1F/BC1T/BC1FL/BC1TL & MOV.S/ABS.S FCSR.Cause preservation */
        0x0101F044u, 0x0101F044u, 0x01805044u, 0x01008044u,
        0x0181F008u, 0x01800008u,

        /* 4705 (10): Safe PIF control bytes (0x40/0x41/0x20/0x21/0x80/0xC1/0x60) ch1 */
        0x00000000u, 0x00000000u, 0x00000000u, 0x00000000u, 0x22222280u,
        0x00018300u, 0x22222280u, 0x00018300u, 0x00000080u, 0x00000080u,

        /* 4706 ( 8): Joybus execution timing (WR64B vs RD64B) & back-to-back WR64B */
        0x00018300u, 0xFFFFFF00u, 0x00018300u, 0xFFFFFF00u,
        0x00000000u, 0x00018300u, 0x22222200u, 0x00000000u,

        /* 4707 ( 8): Joybus TX high-bit markers (0x80, 0x40, 0xC0) */
        0x807E0000u, 0x407E0000u, 0xC07E0000u, 0xBBCC7E00u,
        0x00800103u, 0x00AA7BCCu, 0xAA7BCCFEu, 0xBBCC7E00u,

        /* 4708 ( 8): Joybus RX overflow, pre-seeded RX error bits & 0xFD reset */
        0x00017E00u, 0x00017C00u, 0x0001BB00u, 0xFFFF0144u,
        0x00018300u, 0x017F00A5u, 0x00018300u, 0xFD018300u,

        /* 4709 ( 8): Direct CPU SB 0x7FF / SH 0x7FE / SB 0x7FC partial writes to PIF RAM */
        0x00000000u, 0x00018300u, 0x00000000u, 0x00018300u,
        0x0000AA00u, 0x0000AA00u, 0x55000000u, 0x00000080u,

        /* 4710 ( 8): Direct CPU SW to PIF RAM & pure CPU-constructed Joybus frame */
        0x11203001u, 0x11203001u, 0x00018300u, 0x00000000u,
        0x00018300u, 0x00000000u, 0x11223380u, 0x11223380u,

        /* 4711 ( 8): Unaligned SI_DRAM_ADDR (+1/+4/+5) on WR64B & RD64B */
        0x0026000Cu, 0x0026000Cu, 0x4950575Eu, 0x00260208u,
        0xFEB2C300u, 0x5A5A5A5Au, 0xFEB2C300u, 0xA1B2C301u,
    };
    static const uint32_t starts[14] = {
        0, 1, 11, 19, 27, 35, 41, 51, 59, 67, 75, 83, 91, 99
    };

    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-TIEBREAK4-SILENT";
#else
    const char *label = "NEXT-TIEBREAK4";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);

    uint32_t out[99];
    for (uint32_t i = 0; i < 99u; ++i) {
        out[i] = 0xFFFFFFFFu;
    }
    probe_tiebreak4(out);

    for (uint32_t g = 0; g < 13u; ++g) {
        uint32_t cid = g ? (4699u + g) : 4799u;
        for (uint32_t i = starts[g]; i < starts[g + 1u]; ++i) {
            if (n64p_record_expected(&rec, cid, i - starts[g],
                                     expected[i], out[i], 0xFFFFFFFFu, 0u, 0u)) {
                return;
            }
        }
        if (g == 5u) {
            n64p_checkpoint(&rec);
        }
    }
    n64p_finish(&rec);
}
