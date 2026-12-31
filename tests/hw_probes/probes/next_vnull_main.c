/* VNULL accumulator retention, including the V073 fixture's D -> first VNULL handoff. */
#include "../common/probe_common.h"

#define DMEM ((volatile uint32_t *)0xA4000000u)
#define IMEM ((volatile uint32_t *)0xA4001000u)
#define SP_STATUS (*(volatile uint32_t *)0xA4040010u)
#define SP_DMA_BUSY (*(volatile uint32_t *)0xA4040018u)
#define SP_PC (*(volatile uint32_t *)0xA4080000u)

/* RSP words. Vector load/store offsets are scaled by 16. */
#define LQV(reg, off) (0xC8002000u | ((reg) << 16) | (off))
#define SQV(reg, off) (0xE8002000u | ((reg) << 16) | (off))
#define VEC(fn, vd, vs, vt, e) \
    (0x4A000000u | ((e) << 21) | ((vt) << 16) | ((vs) << 11) | ((vd) << 6) | (fn))
#define VNULL VEC(0x3Fu, 0u, 0u, 0u, 0u)
#define VNOP VEC(0x37u, 0u, 0u, 0u, 0u)
#define VMUDM VEC(0x05u, 0u, 0u, 1u, 0u)
#define V073 VEC(0x3Bu, 0u, 0u, 1u, 0u)
#define VSAR(slice) VEC(0x1Du, 2u, 0u, 0u, slice)
#define WORDS 16u

static const uint32_t c[4] = {0xFFEEDDCCu, 0xBBAA9988u, 0x77665544u, 0x33221100u};
static const uint32_t b[4] = {0x00112233u, 0x44556677u, 0x8899AABBu, 0xCCDDEEFFu};
static const uint32_t zero[4] = {0, 0, 0, 0};
static const uint32_t neg[4] = {0x80018001u, 0x80018001u, 0x80018001u, 0x80018001u};
static const uint32_t pos[4] = {0x7F117F11u, 0x7F117F11u, 0x7F117F11u, 0x7F117F11u};

static uint32_t run_word(uint32_t word, const uint32_t *v0, const uint32_t *v1,
                         uint32_t out[WORDS]) {
    /* Independent RSP launch per case. No RSP reset or accumulator write between
     * launch/control pairs, matching what happens in the external fixture. */
    const uint32_t code[] = {
        LQV(0u, 0u), LQV(1u, 1u), word,
        SQV(0u, 8u),
        VSAR(8u), SQV(2u, 9u),
        VSAR(9u), SQV(2u, 10u),
        VSAR(10u), SQV(2u, 11u),
        0x0000000Du,
    };
    SP_STATUS = 0xAEu;
    for (unsigned poll = 0; SP_DMA_BUSY != 0u; ++poll) {
        if (poll == 65535u) return 0u;
    }
    for (unsigned i = 0; i < 4; ++i) {
        DMEM[i] = v0[i];
        DMEM[4 + i] = v1[i];
    }
    for (unsigned i = 0; i < WORDS; ++i) DMEM[32 + i] = 0xAA55AA55u;
    for (unsigned i = 0; i < sizeof(code) / sizeof(code[0]); ++i) IMEM[i] = code[i];
    SP_PC = 0;
    SP_STATUS = 5u;
    for (unsigned poll = 0; poll < 65536u; ++poll) {
        const uint32_t status = SP_STATUS & 3u;
        if (status == 3u) {
            for (unsigned i = 0; i < WORDS; ++i) out[i] = DMEM[32 + i];
            return 1u;
        }
    }
    return 0u;
}

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    uint32_t out[6][WORDS];
    const uint32_t word[6] = {V073, VNULL, VMUDM, VNOP, VNULL, VMUDM};
    const uint32_t *v0[6] = {c, zero, neg, c, c, zero};
    const uint32_t *v1[6] = {c, b, pos, pos, pos, zero};
    uint32_t completed = 0;
    for (unsigned i = 0; i < 6; ++i) {
        if (!run_word(word[i], v0[i], v1[i], out[i])) break;
        completed++;
    }

    N64PRecorder rec;
#ifdef SILENT_BUILD
    const char *label = "NEXT-VNULL-SILENT";
#else
    const char *label = "NEXT-VNULL";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);
    if (n64p_record_expected(&rec, 5599u, 0u, 6u, completed, 0xFFFFFFFFu, 0u, 0u)) return;
    for (unsigned i = 0; i < 6; ++i) {
        for (unsigned j = 0; j < WORDS; ++j) {
            n64p_record_discovery(&rec, 5500u + i, j, out[i][j], word[i]);
        }
    }
    n64p_finish(&rec);
}
