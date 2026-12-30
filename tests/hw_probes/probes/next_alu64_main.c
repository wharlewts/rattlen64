/* Paired functional probe driver: next_alu64 (Case IDs 4099, 4000-4009).
 * All observations precede the first checkpoint.
 */
#include "../common/probe_common.h"

extern void probe_alu64(uint32_t out[127]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[127] = {
        /* 4099 (1): Preflight magic "AL64" */
        0x414C3634u,

        /* 4000 (12): 64-bit fixed shifts */
        0x12345678u, 0x9ABCDEF0u,
        0x08123456u, 0x789ABCDEu,
        0xF8123456u, 0x789ABCDEu,
        0x9ABCDEF0u, 0x00000000u,
        0x00000000u, 0x08123456u,
        0xFFFFFFFFu, 0xF8123456u,

        /* 4001 (12): 64-bit variable shifts with & 63 masking */
        0x12345678u, 0x9ABCDEF0u,
        0x9ABCDEF0u, 0x00000000u,
        0x00000000u, 0x08123456u,
        0x81234567u, 0x89ABCDEFu,
        0xFFFFFFFFu, 0xF8123456u,
        0xFFFFFFFFu, 0xFFFFFFFFu,

        /* 4002 (12): 32-bit shifts on non-canonical 64-bit inputs */
        0xFFFFFFFFu, 0x80000004u,
        0xFFFFFFFFu, 0x80000008u,
        0x00000000u, 0x40000002u,
        0xFFFFFFFFu, 0x80000004u,
        0x00000000u, 0x40000002u,
        0xFFFFFFFFu, 0x80000004u,

        /* 4003 (12): DMULT / DMULTU */
        0xFFFFFFFFu, 0xFFFFFFFFu, 0x3FFFFFFFu, 0xFFFFFFFDu,
        0x40000000u, 0x00000000u, 0x00000000u, 0x00000000u,
        0xFFFFFFFFu, 0xFFFFFFFDu, 0x00000000u, 0x00000002u,

        /* 4004 (14): MULT / MULTU / DIV / DIVU */
        0xFFFFFFFFu, 0xFFFFFFFFu, 0x00000000u, 0x00000002u,
        0xFFFFFFFFu, 0xFFFFFFFEu, 0x00000000u, 0x00000001u,
        0xFFFFFFFDu, 0xFFFFFFFFu,
        0x80000000u, 0x00000000u,
        0x40000000u, 0x00000001u,

        /* 4005 (16): DDIV / DDIVU / INT64_MIN/-1 / DIV by 0 */
        0xFFFFFFFFu, 0xFFFFFC18u, 0xFFFFFFFFu, 0xFFFFFFFDu,
        0x00000000u, 0xFFFFFFFFu, 0x00000000u, 0xFFFFFFFFu,
        0x80000000u, 0x00000000u, 0x00000000u, 0x00000000u,
        0xFFFFFFFFu, 0x00000005u,
        0x00000001u, 0xFFFFFFFBu,

        /* 4006 (12): LWL / LWR at offsets 0..3 + 64-bit sign-extension */
        0x89ABCDEFu, 0xABCDEF04u, 0xCDEF0304u, 0xEF020304u,
        0xFFFFFFFFu, 0xFFFFFFFFu,
        0x01020389u, 0x010289ABu, 0x0189ABCDu, 0x89ABCDEFu,
        0x12345678u, 0xFFFFFFFFu,

        /* 4007 (12): SWL / SWR at 0..3 + LDL/LDR */
        0x11223344u, 0x55112233u, 0x55661122u, 0x55667711u,
        0x44667788u, 0x33447788u, 0x22334488u, 0x11223344u,
        0x04050607u, 0x08090A0Bu,
        0x06070811u, 0xCC22DD33u,

        /* 4008 (12): SDL / SDR */
        0xF0F1F211u, 0x22334455u,
        0xF0F1F2F3u, 0xF4112233u,
        0x667788F3u, 0xF4F5F6F7u,
        0x33445566u, 0x7788F6F7u,
        0xAAAAAA01u, 0x23456789u, 0xABCDEFBBu, 0xBBBBBBBBu,

        /* 4009 (12): Trapping overflow ADD, ADDI, SUB(BD), DADD, DADDI, DSUB(BD) */
        0x00000131u, 0x5ABE1234u,
        0x00000131u, 0x5ABE1234u,
        0x80000131u, 0x5ABE1234u,
        0x00000131u, 0x5ABE1234u,
        0x00000131u, 0x5ABE1234u,
        0x80000131u, 0x5ABE1234u,
    };
    static const uint32_t starts[12] = {
        0, 1, 13, 25, 37, 49, 63, 79, 91, 103, 115, 127
    };

    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-ALU64-SILENT";
#else
    const char *label = "NEXT-ALU64";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);

    uint32_t out[127];
    for (uint32_t i = 0; i < 127u; ++i) {
        out[i] = 0xFFFFFFFFu;
    }
    probe_alu64(out);

    for (uint32_t g = 0; g < 11u; ++g) {
        uint32_t cid = g ? (3999u + g) : 4099u;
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
