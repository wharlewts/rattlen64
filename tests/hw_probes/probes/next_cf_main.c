/*
 * Batch D (T18-T20) hardware differential probe driver
 * (`next_cf.z64` and `next_cf-silent.z64`).
 *
 * Emits 60 N64P v1 records (<= 64):
 *   - Preflight 1082 (expected,  2 records): FPU FCR0 readback + clean FCSR=0x01000000 (FS=1)
 *   - T18 (id=1018,  discovery,  8 records): `icache_hit_wb_disjoint`
 *       (a) CACHE 0x08/0x04/0x00 TagLo readback at set 0 (0x8023_0000)
 *       (b) Execute at 0x8023_0000, KSEG1 overwrite, CACHE 0x18 (Hit_WB_I)
 *       (c) CACHE 0x10 (Hit_Inval_I) re-fetch verification
 *       (d) Unaligned CACHE 0x19 at 0x8023_0041, +2, +3 (align_mask=3 probe)
 *   - T19 (id=1019,  discovery, 24 records): `mi_repeat_partial_double_edge`
 *       SDL (0..7 at 0xA024_0000..7), SDR (0..7 at 0xA024_0100..7),
 *       SWL (0..3 at 0xA024_0200..3), SWR (0..3 at 0xA024_0300..3)
 *       with MI_MODE Repeat=0x010F (16 B), CRC-32 of 32B window + guard + auto-clear check
 *   - T20 (id=1020,  mixed,     26 records): `fpu_nan_ftz_parity`
 *       VR4300i QNaN vs SNaN across MOV.{S,D}, ADD.{S,D}, CVT.{D.S,S.D,W.S,L.D},
 *       C.EQ.S vs C.SEQ.S, subnormal inputs & FS=1 vs FS=0 underflow + FS|EV
 */
#include "../common/probe_common.h"

extern void probe_t20_preflight(uint32_t out[3]);
extern void probe_t18_tag_ops(uint32_t out[4]);
extern void probe_t18_hit_wb_and_inval(uint32_t out[8]);
extern void probe_t18_unaligned_cache19(uint32_t off, uint32_t out[4]);
extern void probe_t19_mi_repeat_unaligned(uint32_t op_kind, uint32_t off, uint32_t out[2]);
extern void probe_t20_fpu_op(uint32_t op_id,
                             uint32_t fcsr_init,
                             const uint32_t in_words[4],
                             uint32_t out[6]);

/* VR4300i IEEE-754-1985 single/double bit patterns */
#define F32_QNAN_BITS      0x7FBFFFFFu /* fraction MSB (bit 22) = 0 */
#define F32_SNAN_BITS      0x7FC00000u /* fraction MSB (bit 22) = 1 */
#define F32_ONE_BITS       0x3F800000u /* +1.0f */
#define F32_HALF_BITS      0x3F000000u /* +0.5f */
#define F32_MIN_NORM_BITS  0x00800000u /* +2^-126 (smallest normal) */
#define F32_SUBNORM_BITS   0x00400000u /* +2^-127 (subnormal) */

#define F64_QNAN_HI        0x7FF7FFFFu /* fraction MSB (bit 51) = 0 */
#define F64_QNAN_LO        0xFFFFFFFFu
#define F64_SNAN_HI        0x7FF80000u /* fraction MSB (bit 51) = 1 */
#define F64_SNAN_LO        0x00000000u
#define F64_SNAN_PAY_LO    0x12345678u /* non-zero payload for MOV.D test */
#define F64_ONE_HI         0x3FF00000u /* +1.0d */
#define F64_ONE_LO         0x00000000u

#define FCSR_FS1           0x01000000u
#define FCSR_FS0           0x00000000u
#define FCSR_FS1_C1        0x01800000u
#define FCSR_FSEV     0x01000800u /* FPCSR_FS | FPCSR_EV */

/* Reflected IEEE 802.3 CRC-32 over big-endian u32 word (matches zlib.crc32) */
static uint32_t crc32_be32_step(uint32_t crc, uint32_t w) {
    for (int shift = 24; shift >= 0; shift -= 8) {
        uint32_t byte = (w >> (uint32_t)shift) & 0xFFu;
        crc ^= byte;
        for (int b = 0; b < 8; b++) {
            if ((crc & 1u) != 0u) {
                crc = (crc >> 1) ^ 0xEDB88320u;
            } else {
                crc >>= 1;
            }
        }
    }
    return crc;
}

static uint32_t crc32_window8(volatile const uint32_t *win) {
    uint32_t crc = 0xFFFFFFFFu;
    for (uint32_t i = 0u; i < 8u; i++) {
        crc = crc32_be32_step(crc, win[i]);
    }
    return crc ^ 0xFFFFFFFFu;
}

/* Pack exc_count[31:28], ExcCode[22:18], and FCSR[24:23,17:0] without IP leakage */
static uint32_t pack_fpu_status(uint32_t exc_count, uint32_t first_cause, uint32_t fcsr) {
    uint32_t ec = (exc_count > 15u) ? 15u : exc_count;
    uint32_t exccode = (first_cause >> 2) & 0x1Fu;
    return (ec << 28) | (exccode << 18) | (fcsr & 0x0183FFFFu);
}

/* Pack exc_count[23:16], BD|0|CE[11:8], ExcCodeBits[6:2] (no IP[15:8] leakage) */
static uint32_t pack_exc_summary(uint32_t exc_count, uint32_t first_cause) {
    return ((exc_count & 0xFFu) << 16)
         | (((first_cause >> 28) & 0xFu) << 8)
         | (first_cause & 0x7Cu);
}

static void run_t20_fpu_disc(N64PRecorder *rec,
                             uint32_t param_idx,
                             uint32_t op_id,
                             uint32_t fcsr_init,
                             uint32_t a_hi,
                             uint32_t a_lo,
                             uint32_t b_hi,
                             uint32_t b_lo,
                             int use_hi32,
                             int emit_lo_pair) {
    uint32_t in_w[4] = { a_hi, a_lo, b_hi, b_lo };
    uint32_t out[6]  = { 0u, 0u, 0u, 0u, 0u, 0u };
    probe_t20_fpu_op(op_id, fcsr_init, in_w, out);

    uint32_t primary = use_hi32 ? out[1] : out[0];
    uint32_t status  = pack_fpu_status(out[3], out[4], out[2]);
    n64p_record_discovery(rec, 1020u, param_idx, primary, status);
    if (emit_lo_pair) {
        n64p_record_discovery(rec, 1020u, param_idx + 1u, out[1], out[0]);
    }
}

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
#if defined(SILENT_BUILD) && (SILENT_BUILD != 0)
    const char *label = "NEXT-CF-SILENT";
#else
    const char *label = "NEXT-CF";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);

    /* =====================================================================
     * Preflight 1082 (expected, 2 records): FCR0 readback + FCSR = 0x01000000
     * ===================================================================== */
    {
        uint32_t pre[3] = { 0u, 0u, 0u };
        probe_t20_preflight(pre);
        /* param=0: VR4300i FPU Imp = 0x0A in bits [15:8] */
        if (n64p_record_expected(&rec, 1082u, 0u,
                                 0x00000A00u, pre[0], 0x0000FF00u,
                                 pre[0], pre[2])) return;
        /* param=1: Clean FCSR = 0x01000000 (FS=1, all Cause/Enable/Flags/RM=0) */
        if (n64p_record_expected(&rec, 1082u, 1u,
                                 FCSR_FS1, pre[1], 0x0183FFFFu,
                                 pre[1], pre[2])) return;
    }

    /* =====================================================================
     * T18 (id=1018, discovery, 8 records): `icache_hit_wb_disjoint`
     * ===================================================================== */
    n64p_checkpoint(&rec);
    {
        /* (a) CACHE 0x08 / 0x04 / 0x00 TagLo readback at 0x8023_0000 (set 0) */
        uint32_t tags[4] = { 0u, 0u, 0u, 0u };
        probe_t18_tag_ops(tags);
        n64p_record_discovery(&rec, 1018u, 0u, tags[0], tags[1]);
        n64p_record_discovery(&rec, 1018u, 1u, tags[2], tags[3]);

        /* (b)+(c) Execute at 0x8023_0000, KSEG1 overwrite, Hit_WB_I & Hit_Inval_I */
        uint32_t wb[8] = { 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u };
        probe_t18_hit_wb_and_inval(wb);
        n64p_record_discovery(&rec, 1018u, 2u,
                              ((wb[0] & 0xFFFFu) << 16) | (wb[1] & 0xFFFFu),
                              wb[2]);
        n64p_record_discovery(&rec, 1018u, 3u, wb[3], wb[4]);
        n64p_record_discovery(&rec, 1018u, 4u,
                              ((wb[5] & 0xFFFFu) << 16) | (wb[7] & 0xFFFFu),
                              wb[6]);

        /* (d) Unaligned CACHE 0x19 at 0x8023_0041, +2, +3 (align_mask=3 probe) */
        for (uint32_t off = 1u; off <= 3u; off++) {
            uint32_t uobs[4] = { 0u, 0u, 0u, 0u };
            probe_t18_unaligned_cache19(off, uobs);
            uint32_t exc_sum = pack_exc_summary(uobs[0], uobs[1]);
            n64p_record_discovery(&rec, 1018u, 4u + off, exc_sum, uobs[3]);
        }
    }

    /* =====================================================================
     * T19 (id=1019, discovery, 24 records): `mi_repeat_partial_double_edge`
     *   param  0.. 7: SDL at 0xA024_0000 + 0..7
     *   param  8..15: SDR at 0xA024_0100 + 0..7
     *   param 16..19: SWL at 0xA024_0200 + 0..3
     *   param 20..23: SWR at 0xA024_0300 + 0..3
     * ===================================================================== */
    n64p_checkpoint(&rec);
    {
        static const uint32_t op_counts[4] = { 8u, 8u, 4u, 4u };
        uint32_t param = 0u;

        for (uint32_t op = 0u; op < 4u; op++) {
            uint32_t base_addr = 0xA0240000u + (op << 8);
            volatile uint32_t *pre  = (volatile uint32_t *)(uintptr_t)(base_addr - 8u);
            volatile uint32_t *win  = (volatile uint32_t *)(uintptr_t)base_addr;
            volatile uint32_t *post = (volatile uint32_t *)(uintptr_t)(base_addr + 32u);

            for (uint32_t off = 0u; off < op_counts[op]; off++) {
                /* Seed 8B pre-guard, 32B test slot (0xAA000000 | idx), 8B post-guard */
                pre[0]  = 0x55550000u;
                pre[1]  = 0x55550001u;
                for (uint32_t w = 0u; w < 8u; w++) {
                    win[w] = 0xAA000000u | (param * 8u + w);
                }
                post[0] = 0xBBBB0000u;
                post[1] = 0xBBBB0001u;

                uint32_t modes[2] = { 0u, 0u };
                probe_t19_mi_repeat_unaligned(op, off, modes);

                uint32_t crc = crc32_window8(win);
                uint32_t guards_ok = (pre[0]  == 0x55550000u && pre[1]  == 0x55550001u
                                   && post[0] == 0xBBBB0000u && post[1] == 0xBBBB0001u) ? 1u : 0u;
                uint32_t detail = (guards_ok << 24)
                                | ((modes[0] & 0xFFu) << 16)
                                | ((modes[1] & 0xFFu) << 8)
                                | ((op << 4) | (off & 0xFu));
                n64p_record_discovery(&rec, 1019u, param, crc, detail);
                param++;
            }
        }
    }

    /* =====================================================================
     * T20 (id=1020, 26 records): `fpu_nan_ftz_parity`
     * ===================================================================== */
    n64p_checkpoint(&rec);
    {
        /* param=0 (expected): MOV.S raw bit preservation on SNaN with FS|EV (zero trap) */
        {
            uint32_t in_w[4] = { 0u, F32_SNAN_BITS, 0u, 0u };
            uint32_t out[6]  = { 0u, 0u, 0u, 0u, 0u, 0u };
            probe_t20_fpu_op(0u, FCSR_FSEV, in_w, out);
            uint32_t obs_chk = (out[3] != 0u) ? 0xFFFFFFFFu : out[0];
            uint32_t status  = pack_fpu_status(out[3], out[4], out[2]);
            if (n64p_record_expected(&rec, 1020u, 0u,
                                     F32_SNAN_BITS, obs_chk, 0xFFFFFFFFu,
                                     out[2], status)) return;
        }

        /* param=1 (expected): MOV.D raw bit preservation on SNaN+payload with FS|EV (zero trap) */
        {
            uint32_t in_w[4] = { F64_SNAN_HI, F64_SNAN_PAY_LO, 0u, 0u };
            uint32_t out[6]  = { 0u, 0u, 0u, 0u, 0u, 0u };
            probe_t20_fpu_op(1u, FCSR_FSEV, in_w, out);
            uint32_t obs_chk = (out[3] != 0u || out[0] != F64_SNAN_PAY_LO) ? 0xFFFFFFFFu : out[1];
            uint32_t status  = pack_fpu_status(out[3], out[4], out[2]);
            if (n64p_record_expected(&rec, 1020u, 1u,
                                     F64_SNAN_HI, obs_chk, 0xFFFFFFFFu,
                                     out[0], status)) return;
        }

        /* param=2..3 (discovery): ADD.S with QNaN vs SNaN (+ 1.0f, FS=1) */
        run_t20_fpu_disc(&rec, 2u, 2u, FCSR_FS1, 0u, F32_QNAN_BITS, 0u, F32_ONE_BITS, 0, 0);
        run_t20_fpu_disc(&rec, 3u, 2u, FCSR_FS1, 0u, F32_SNAN_BITS, 0u, F32_ONE_BITS, 0, 0);

        /* param=4..7 (discovery): ADD.D with QNaN vs SNaN (+ 1.0d, FS=1; hi+status & hi+lo) */
        run_t20_fpu_disc(&rec, 4u, 3u, FCSR_FS1, F64_QNAN_HI, F64_QNAN_LO, F64_ONE_HI, F64_ONE_LO, 1, 1);
        run_t20_fpu_disc(&rec, 6u, 3u, FCSR_FS1, F64_SNAN_HI, F64_SNAN_LO, F64_ONE_HI, F64_ONE_LO, 1, 1);

        /* param=8..9 (discovery): CVT.D.S on QNaN & SNaN */
        run_t20_fpu_disc(&rec, 8u, 4u, FCSR_FS1, 0u, F32_QNAN_BITS, 0u, 0u, 1, 0);
        run_t20_fpu_disc(&rec, 9u, 4u, FCSR_FS1, 0u, F32_SNAN_BITS, 0u, 0u, 1, 0);

        /* param=10..11 (discovery): CVT.S.D on QNaN & SNaN */
        run_t20_fpu_disc(&rec, 10u, 5u, FCSR_FS1, F64_QNAN_HI, F64_QNAN_LO, 0u, 0u, 0, 0);
        run_t20_fpu_disc(&rec, 11u, 5u, FCSR_FS1, F64_SNAN_HI, F64_SNAN_LO, 0u, 0u, 0, 0);

        /* param=12..13 (discovery): CVT.W.S on QNaN & SNaN */
        run_t20_fpu_disc(&rec, 12u, 6u, FCSR_FS1, 0u, F32_QNAN_BITS, 0u, 0u, 0, 0);
        run_t20_fpu_disc(&rec, 13u, 6u, FCSR_FS1, 0u, F32_SNAN_BITS, 0u, 0u, 0, 0);

        /* param=14..15 (discovery): CVT.L.D on QNaN & SNaN */
        run_t20_fpu_disc(&rec, 14u, 7u, FCSR_FS1, F64_QNAN_HI, F64_QNAN_LO, 0u, 0u, 1, 0);
        run_t20_fpu_disc(&rec, 15u, 7u, FCSR_FS1, F64_SNAN_HI, F64_SNAN_LO, 0u, 0u, 1, 0);

        /* param=16 (expected): C.EQ.S (non-signaling) on QNaN vs 1.0 (pre-seeded C=1 -> C=0, no trap) */
        {
            uint32_t in_w[4] = { 0u, F32_QNAN_BITS, 0u, F32_ONE_BITS };
            uint32_t out[6]  = { 0u, 0u, 0u, 0u, 0u, 0u };
            probe_t20_fpu_op(8u, FCSR_FS1_C1, in_w, out);
            uint32_t status = pack_fpu_status(out[3], out[4], out[2]);
            if (n64p_record_expected(&rec, 1020u, 16u,
                                     FCSR_FS1, status, 0xFF83FFFFu,
                                     out[2], status)) return;
        }

        /* param=17..19 (discovery): C.EQ.S on SNaN, C.SEQ.S on QNaN & SNaN (pre-seeded C=1) */
        {
            static const uint32_t cmp_ops[3]  = { 8u, 9u, 9u };
            static const uint32_t cmp_nans[3] = { F32_SNAN_BITS, F32_QNAN_BITS, F32_SNAN_BITS };
            for (uint32_t k = 0u; k < 3u; k++) {
                uint32_t in_w[4] = { 0u, cmp_nans[k], 0u, F32_ONE_BITS };
                uint32_t out[6]  = { 0u, 0u, 0u, 0u, 0u, 0u };
                probe_t20_fpu_op(cmp_ops[k], FCSR_FS1_C1, in_w, out);
                uint32_t status = pack_fpu_status(out[3], out[4], out[2]);
                n64p_record_discovery(&rec, 1020u, 17u + k, out[2], status);
            }
        }

        /* param=20 (expected): Subnormal input (0x00400000 + 0.0) with FS=1 -> FPE Cause.E */
        {
            uint32_t in_w[4] = { 0u, F32_SUBNORM_BITS, 0u, 0u };
            uint32_t out[6]  = { 0u, 0u, 0u, 0u, 0u, 0u };
            probe_t20_fpu_op(2u, FCSR_FS1, in_w, out);
            uint32_t status = pack_fpu_status(out[3], out[4], out[2]);
            if (n64p_record_expected(&rec, 1020u, 20u,
                                     0x113E0000u, status, 0xFFFE0000u,
                                     out[0], status)) return;
        }

        /* param=21 (expected): Subnormal input (0x00400000 + 0.0) with FS=0 -> FPE Cause.E */
        {
            uint32_t in_w[4] = { 0u, F32_SUBNORM_BITS, 0u, 0u };
            uint32_t out[6]  = { 0u, 0u, 0u, 0u, 0u, 0u };
            probe_t20_fpu_op(2u, FCSR_FS0, in_w, out);
            uint32_t status = pack_fpu_status(out[3], out[4], out[2]);
            if (n64p_record_expected(&rec, 1020u, 21u,
                                     0x103E0000u, status, 0xFFFE0000u,
                                     out[0], status)) return;
        }

        /* param=22 (expected): Underflow MUL.S (MIN_NORM * 0.5) with FS=1 -> flushed +0.0, no trap */
        {
            uint32_t in_w[4] = { 0u, F32_MIN_NORM_BITS, 0u, F32_HALF_BITS };
            uint32_t out[6]  = { 0u, 0u, 0u, 0u, 0u, 0u };
            probe_t20_fpu_op(10u, FCSR_FS1, in_w, out);
            uint32_t obs_chk = (out[3] != 0u) ? 0xFFFFFFFFu : out[0];
            uint32_t status  = pack_fpu_status(out[3], out[4], out[2]);
            if (n64p_record_expected(&rec, 1020u, 22u,
                                     0x00000000u, obs_chk, 0xFFFFFFFFu,
                                     out[0], status)) return;
        }

        /* param=23 (expected): Underflow MUL.S (MIN_NORM * 0.5) with FS=0 -> FPE Cause.E */
        {
            uint32_t in_w[4] = { 0u, F32_MIN_NORM_BITS, 0u, F32_HALF_BITS };
            uint32_t out[6]  = { 0u, 0u, 0u, 0u, 0u, 0u };
            probe_t20_fpu_op(10u, FCSR_FS0, in_w, out);
            uint32_t status = pack_fpu_status(out[3], out[4], out[2]);
            if (n64p_record_expected(&rec, 1020u, 23u,
                                     0x103E0000u, status, 0xFFFE0000u,
                                     out[0], status)) return;
        }

        /* param=24 (expected): Underflow MUL.S with FCSR (FS|EV = 0x01000800) -> flushed +0.0 */
        {
            uint32_t in_w[4] = { 0u, F32_MIN_NORM_BITS, 0u, F32_HALF_BITS };
            uint32_t out[6]  = { 0u, 0u, 0u, 0u, 0u, 0u };
            probe_t20_fpu_op(10u, FCSR_FSEV, in_w, out);
            uint32_t obs_chk = (out[3] != 0u) ? 0xFFFFFFFFu : out[0];
            uint32_t status  = pack_fpu_status(out[3], out[4], out[2]);
            if (n64p_record_expected(&rec, 1020u, 24u,
                                     0x00000000u, obs_chk, 0xFFFFFFFFu,
                                     out[0], status)) return;
        }

        /* param=25 (discovery): ADD.S with SNaN under FCSR (FS|EV = 0x01000800) */
        run_t20_fpu_disc(&rec, 25u, 2u, FCSR_FSEV, 0u, F32_SNAN_BITS, 0u, F32_ONE_BITS, 0, 0);
    }

    n64p_finish(&rec);
}
