/* Paired functional probe driver: next_rspvu (Case IDs 4399, 4300-4309).
 * All observations precede the first checkpoint.
 */
#include "../common/probe_common.h"

extern void probe_rspvu(uint32_t out[126]);

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    static const uint32_t expected[126] = {
        0x52535056u, 0x00000003u, 0x7FFF8001u, 0x7FFE0000u,
        0x20000000u, 0xF0000000u, 0xFFFF0000u, 0x7FFE0000u,
        0x20000000u, 0x00000000u, 0x0000FFFFu, 0x00000000u,
        0x00000000u, 0xFFFF0000u, 0x80008000u, 0x80028002u,
        0x80008002u, 0x80008000u, 0x40003FFFu, 0x3FFFFFFEu,
        0x10000000u, 0x18000000u, 0xC000C000u, 0x3FFFFFFFu,
        0x10000000u, 0xF8000000u, 0x00008000u, 0x00010001u,
        0x00000001u, 0x00000000u, 0x7FFF8000u, 0x7FFF0001u,
        0x7FFF0001u, 0x80000000u, 0x7FFF8000u, 0x7FFF0000u,
        0x40000000u, 0xE0000000u, 0xFFFF0000u, 0xFFFF0000u,
        0x40000000u, 0x00000000u, 0x7FFF8000u, 0x7FFFFFFFu,
        0x7FFF0001u, 0x80000000u, 0x00000000u, 0x00020002u,
        0x00000002u, 0x00000000u, 0x80007FFFu, 0x00000000u,
        0x2468FFFFu, 0x000A0000u, 0x00000086u, 0x7FFF8000u,
        0x00010000u, 0x2468FFFFu, 0x00000000u, 0x0000A702u,
        0x7FFE8000u, 0xFFFE0000u, 0x00018000u, 0xFFFF0000u,
        0x000000B6u, 0x0001FFFFu, 0x00010000u, 0x00000008u,
        0x7FFF8000u, 0xFFFF0000u, 0x000000F7u, 0x7FFFFFFFu,
        0x00010000u, 0x00000049u, 0x0005FFFBu, 0x0008FFF8u,
        0x80008000u, 0x0000FFFEu, 0x0CAA75BAu, 0x00000020u,
        0x0005FFFBu, 0x0008FFF8u, 0x00000000u, 0x00000000u,
        0x00007538u, 0x0005FFFBu, 0x0008FFF7u, 0x00007538u,
        0x7FFFFFFFu, 0xFFFF0000u, 0x7FFFC000u, 0x000709ACu,
        0x00007FFFu, 0xFFFF7FDFu, 0x7FFFFFFFu, 0x7FFFC000u,
        0x3FFFE000u, 0xFFFF0000u, 0x007FFFC0u, 0x003FFFE0u,
        0x01000100u, 0x03000300u, 0x01000100u, 0x05000500u,
        0x7FFF7FFFu, 0x00008000u, 0x00000000u, 0x00000000u,
        0x15161718u, 0x191A1B1Cu, 0x1D1E1F00u, 0x03000400u,
        0x05000620u, 0x21222324u, 0x01000200u, 0x03000480u,
        0x00070008u, 0x00A5A6A7u, 0x00000001u, 0x00020003u,
        0x01010102u, 0x01030104u, 0x07070700u, 0x07010702u,
        0x80007FFFu, 0x7FFFFFFFu,
    };
    static const uint32_t starts[12] = { 0, 2, 18, 34, 50, 62, 74, 88, 100, 108, 118, 126 };
    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-RSPVU-SILENT";
#else
    const char *label = "NEXT-RSPVU";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    uint32_t out[126];
    for (uint32_t i = 0; i < 126u; ++i) out[i] = 0xFFFFFFFFu;
    probe_rspvu(out);
    for (uint32_t g = 0; g < 11u; ++g) {
        uint32_t cid = g ? (4299u + g) : 4399u;
        for (uint32_t i = starts[g]; i < starts[g + 1u]; ++i) {
            if (n64p_record_expected(&rec, cid, i - starts[g],
                                     expected[i], out[i], 0xFFFFFFFFu, 0u, 0u)) return;
        }
        if (g == 4u) n64p_checkpoint(&rec);
    }
    n64p_finish(&rec);
}
