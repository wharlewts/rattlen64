/* Paired functional probe driver: next_fpext (Case IDs 4199, 4100-4109).
 * All observations precede the first checkpoint.
 */
#include "../common/probe_common.h"

extern void probe_fpext(uint32_t out[119]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[119] = {
        /* 4199 (1): Preflight magic "FPEX" */
        0x46504558u,

        /* 4100 (12): Subnormal outputs (underflow) FS=1 vs FS=0 */
        0x00000000u, 0x0100300Cu,   /* FS=1 RM=RN MUL.S -> +0.0, Cause|Flags U|I */
        0x00800000u, 0x0100300Eu,   /* FS=1 RM=RP MUL.S -> +2^-126 (min normal!) */
        0x00000000u, 0x0100300Cu,   /* FS=1 RM=RN DIV.S -> +0.0 */
        0x00000000u, 0x0100300Cu,   /* FS=1 RM=RN MUL.D -> +0.0 */
        0xDEADBEEFu, 0x103E0000u,   /* FS=0 RM=RN MUL.S -> FPE Cause.E */
        0xDEADBEEFu, 0x103E0000u,   /* FS=0 RM=RN MUL.D -> FPE Cause.E */

        /* 4101 (12): Subnormal inputs under FS=1 -> VR4300i traps E */
        0xDEADBEEFu, 0x113E0000u,
        0xDEADBEEFu, 0x113E0000u,
        0xDEADBEEFu, 0x113E0000u,
        0xDEADBEEFu, 0x113E0000u,
        0xDEADBEEFu, 0x113E0000u,
        0xDEADBEEFu, 0x113E0000u,

        /* 4102 (12): ROUND/TRUNC/CEIL/FLOOR.W.S ignoring FCSR.RM=3 */
        0x00000002u, 0x01001007u,
        0x00000004u, 0x01001007u,
        0xFFFFFFFEu, 0x01001007u,
        0xFFFFFFFEu, 0x01001007u,
        0xFFFFFFFFu, 0x01001007u,
        0x00000002u, 0x01001007u,

        /* 4103 (12): CVT.W.S / CVT.W.D boundaries, -Inf, QNaN
         * On VR4300i silicon, out-of-i32-range, Inf, and NaN raise Unimplemented (E). */
        0x80000000u, 0x01000000u,
        0xDEADBEEFu, 0x113E0000u,
        0xDEADBEEFu, 0x113E0000u,
        0xDEADBEEFu, 0x113E0000u,
        0xDEADBEEFu, 0x113E0000u,
        0x7FFFFFFFu, 0x01000000u,

        /* 4104 (12): CVT.L.{S,D} and ROUND/TRUNC/CEIL/FLOOR.L.D */
        0x00000001u, 0x00000000u,
        0xFFFFFFFEu, 0xFFFFFFFFu,
        0x00000002u, 0x01001007u,
        0xFFFFFFFEu, 0x01001007u,
        0xFFFFFFFFu, 0x01001007u,
        0xFFFFFFFEu, 0x01001007u,

        /* 4105 (12): CVT.L.{S,D} 2^52, 2^53-1, >=2^53, Inf, QNaN -> E trap */
        0x00100000u, 0x01000000u,
        0x001FFFFFu, 0x01000000u,
        0xDEADBEEFu, 0x113E0000u,
        0xDEADBEEFu, 0x113E0000u,
        0xDEADBEEFu, 0x113E0000u,
        0xDEADBEEFu, 0x113E0000u,

        /* 4106 (12): All 16 C.cond.S and C.cond.D masks */
        0x0000CCCCu, 0x00000000u,
        0x0000F0F0u, 0x00000000u,
        0x0000AAAAu, 0x0000FF00u,
        0x0000CCCCu, 0x00000000u,
        0x0000F0F0u, 0x00000000u,
        0x0000AAAAu, 0x0000FF00u,

        /* 4107 (12): SQRT.S / SQRT.D on -0.0, -1.0, +Inf */
        0x80000000u, 0x01000000u,
        0x7FBFFFFFu, 0x01010040u,
        0x7F800000u, 0x01000000u,
        0x80000000u, 0x01000000u,
        0x7FF7FFFFu, 0x01010040u,
        0x7FF00000u, 0x01000000u,

        /* 4108 (12): ABS.{S,D} and NEG.{S,D} on +/-0.0 and VR4300i QNaN
         * On VR4300i silicon, QNaN (bit 22/51 = 0) input traps Unimplemented (E). */
        0x00000000u, 0x01000000u,
        0x80000000u, 0x01000000u,
        0x00000000u, 0x01000000u,
        0xDEADBEEFu, 0x113E0000u,
        0xDEADBEEFu, 0x113E0000u,
        0xDEADBEEFu, 0x113E0000u,

        /* 4109 (10): Enabled FPU traps (Z, Z in BD, V, O [Cause O|I], CTC1) */
        0x0011003Cu, 0x01008400u,
        0x8011003Cu, 0x01008400u,
        0x0011003Cu, 0x01010800u,
        0x0011003Cu, 0x01005200u,
        0x0011003Cu, 0x01010800u,
    };
    static const uint32_t starts[12] = {
        0, 1, 13, 25, 37, 49, 61, 73, 85, 97, 109, 119
    };

    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-FPEXT-SILENT";
#else
    const char *label = "NEXT-FPEXT";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);

    uint32_t out[119];
    for (uint32_t i = 0; i < 119u; ++i) {
        out[i] = 0xFFFFFFFFu;
    }
    probe_fpext(out);

    for (uint32_t g = 0; g < 11u; ++g) {
        uint32_t cid = g ? (4099u + g) : 4199u;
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
