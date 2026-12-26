/*
 * Batch A (T01-T07) hardware differential probe driver (`next_tc.z64` and `next_tc-silent.z64`).
 *
 * Emits 56 N64P v1 records (<= 64):
 *   - Preflight id=1000 (2 records, mode=expected):
 *       index=0: CP0 Compare write/readback (0x12345678)
 *       index=1: SYSCALL sanity control (ExcCode=8, CE=0, BD=0, exc_count=1, EPC match)
 *   - T01 id=1001 (15 records, mode=discovery) `timer_boundary_3_2`:
 *       5 (offset, mode) pairs x 3 sub-records (poll, write_window, cp0_state):
 *         (3, 2), (2, 2), (3, 0), (3, 1), (4, 2)
 *   - T02 id=1002 (6 records, mode=discovery) `timer_count_write_hazard`:
 *       index=0..3: MTC0 Count (OLD=0x10000000 -> NEW=0x20000000) -> 0..3 NOPs -> MFC0 Count
 *       index=4:    MTC0 Count = Compare (0x30000000) directly -> Cause.IP7 latch check
 *       index=5:    MTC0 Count = Compare - 1 (0x2FFFFFFF) control -> natural tick Cause.IP7 check
 *   - T03 id=1003 (6 records, mode=discovery) `timer_half_cycle_phase`:
 *       index=0..3: Back-to-back MFC0 Count pairs across 0..3 NOPs (Phase A & Phase B)
 *       index=4:    MFC0 Count pre-branch -> MFC0 Count IN taken branch delay slot (Phase A & B)
 *       index=5:    MFC0 Count IN taken branch delay slot -> MFC0 Count AT target (Phase A & B)
 *   - T04 id=1004 (4 records, mode=discovery) `cop2_swc2_word_lane`:
 *       index=0..1: SWC2 $9, 0($a0) (CU2=1): exc/cause + full 64-bit mem_after
 *       index=2..3: SWC2 $9, 4($a0) (CU2=1): exc/cause + full 64-bit mem_after
 *   - T05 id=1005 (7 records, mode=discovery) `cop2_lwc2_cross_reg`:
 *       index=0..2: LWC2 $9, 0($a0) -> exc/cause, DMFC2 $9 (hi/lo), DMFC2 $10 (hi/lo)
 *       index=3..4: LWC2 $9, 4($a0) -> exc/cause, DMFC2 $9 (hi/lo)
 *       index=5..6: LWC2 $9, 0($a0) -> SDC2 $10, 0($a1): exc/cause + full 64-bit mem_after
 *   - T06 id=1006 (10 records, mode=discovery) `cop2_unaligned_matrix`:
 *       5 misaligned COP2 ops x 2 sub-records (cause_meta, badvaddr_epc) with fresh BadVAddr sentinel:
 *         LWC2(+2, CU2=1), SWC2(+2, CU2=1), LDC2(+4, CU2=1), SDC2(+4, CU2=1), SDC2(+4, CU2=0)
 *   - T07 id=1007 (6 records, mode=discovery) `cop2_reserved_ce_field`:
 *       3 reserved COP2 opcodes (CU2=1) x 2 sub-records (cause_epc, opcode_exc):
 *         DCFC2 (0x48684800), DCTC2 (0x48E84800), COP2 rs=0x08 (0x49000000)
 */
#include "../common/probe_common.h"

#define CAUSE_CHECK_MASK     0xB000007Cu /* BD[31] | CE[29:28] | ExcCode[6:2] */
#define BADVADDR_SEED_ADDR   (COP2_BUF_ADDR + 0x82u) /* 0xA03F_D082 */

typedef struct {
    uint32_t w0;
    uint32_t w1;
    uint32_t w2;
    uint32_t w3;
    uint32_t w4;
    uint32_t w5;
    uint32_t w6;
    uint32_t w7;
    uint32_t w8;
    uint32_t w9;
    uint32_t w10;
    uint32_t w11;
} NextTcObs;

extern void probe_next_tc_case(NextTcObs *out, uint32_t case_id, uint32_t arg0, uint32_t arg1);

static void zero_obs(NextTcObs *o) {
    o->w0 = 0u;  o->w1 = 0u;  o->w2 = 0u;  o->w3 = 0u;
    o->w4 = 0u;  o->w5 = 0u;  o->w6 = 0u;  o->w7 = 0u;
    o->w8 = 0u;  o->w9 = 0u;  o->w10 = 0u; o->w11 = 0u;
}

typedef struct {
    uint32_t offset;
    uint32_t mode;
} T01Pair;

static const T01Pair g_t01_pairs[5] = {
    { 3u, 2u }, /* delay-slot boundary 3 */
    { 2u, 2u }, /* delay-slot boundary 2 */
    { 3u, 0u }, /* normal boundary 3 */
    { 3u, 1u }, /* branch-after boundary 3 */
    { 4u, 2u }, /* delay-slot anchor 4 */
};

static uint32_t pack_ip7_timeline(uint32_t c_before, uint32_t c_0, uint32_t c_mid, uint32_t c_late) {
    uint32_t b0 = (c_before >> 15) & 1u;
    uint32_t b1 = (c_0 >> 15) & 1u;
    uint32_t b2 = (c_mid >> 15) & 1u;
    uint32_t b3 = (c_late >> 15) & 1u;
    return (b0 << 24) | (b1 << 16) | (b2 << 8) | b3;
}

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
#if defined(SILENT_BUILD) && (SILENT_BUILD != 0)
    const char *label = "NEXT-TC-SILENT";
#else
    const char *label = "NEXT-TC";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);

    NextTcObs obs;

    /* ---------------------------------------------------------------------
     * Preflight 1000 (mode=expected): Compare readback + SYSCALL control
     * --------------------------------------------------------------------- */
    const uint32_t cmp_sentinel = 0x12345678u;
    zero_obs(&obs);
    probe_next_tc_case(&obs, 1000u, 0u, cmp_sentinel);
    if (n64p_record_expected(&rec, 1000u, 0u,
                             cmp_sentinel, obs.w0, 0xFFFFFFFFu,
                             cmp_sentinel, obs.w0)) {
        return;
    }

    zero_obs(&obs);
    probe_next_tc_case(&obs, 1000u, 1u, 0u);
    {
        uint32_t epc_and_cnt_ok = (obs.w2 == 1u && obs.w1 == obs.w3) ? 1u : 0u;
        uint32_t obs_val = (obs.w0 & CAUSE_CHECK_MASK) | epc_and_cnt_ok;
        if (n64p_record_expected(&rec, 1000u, 1u,
                                 0x00000021u, obs_val, 0xB000007Du,
                                 obs.w0, obs.w1)) {
            return;
        }
    }

    /* ---------------------------------------------------------------------
     * T01 (1001): timer_boundary_3_2 — 5 pairs x 3 sub-records = 15 records
     * --------------------------------------------------------------------- */
    for (uint32_t i = 0u; i < 5u; i++) {
        n64p_checkpoint(&rec);
        zero_obs(&obs);
        probe_next_tc_case(&obs, 1001u, g_t01_pairs[i].offset, g_t01_pairs[i].mode);

        uint32_t loop_delta  = obs.w2 - obs.w0; /* count_after_loop - count_before */
        uint32_t cmp_delta   = obs.w1 - obs.w0; /* compare_val - count_before */
        uint32_t write_delta = obs.w7 - obs.w6; /* count_after_write - count_before_twin */

        uint32_t p0_aux = ((obs.w5 & 1u) << 31) | (obs.w4 & 0x7FFFFFFFu);
        n64p_record_discovery(&rec, 1001u, i * 3u + 0u, p0_aux, loop_delta);

        uint32_t p1_aux = ((cmp_delta & 0xFFFFu) << 16) | (write_delta & 0xFFFFu);
        n64p_record_discovery(&rec, 1001u, i * 3u + 1u, p1_aux, obs.w8);

        n64p_record_discovery(&rec, 1001u, i * 3u + 2u, obs.w9, obs.w10);
    }

    /* ---------------------------------------------------------------------
     * T02 (1002): timer_count_write_hazard — 6 records
     * --------------------------------------------------------------------- */
    n64p_checkpoint(&rec);
    for (uint32_t n = 0u; n < 4u; n++) {
        zero_obs(&obs);
        probe_next_tc_case(&obs, 1002u, n, 0u);
        /* aux = imm_read (distinguishes OLD 0x1000xxxx vs NEW 0x2000xxxx + delta),
         * detail = settled_read - NEW (0x20000000) */
        n64p_record_discovery(&rec, 1002u, n, obs.w0, obs.w1 - obs.w2);
    }

    /* 1002.4: MTC0 Count = Compare (0x30000000) directly */
    n64p_checkpoint(&rec);
    zero_obs(&obs);
    probe_next_tc_case(&obs, 1002u, 4u, 0u);
    n64p_record_discovery(&rec, 1002u, 4u,
                          pack_ip7_timeline(obs.w0, obs.w1, obs.w2, obs.w3),
                          obs.w4 - obs.w5);

    /* 1002.5: MTC0 Count = Compare - 1 (0x2FFFFFFF) control */
    zero_obs(&obs);
    probe_next_tc_case(&obs, 1002u, 5u, 0u);
    n64p_record_discovery(&rec, 1002u, 5u,
                          pack_ip7_timeline(obs.w0, obs.w1, obs.w2, obs.w3),
                          obs.w4 - obs.w5);

    /* ---------------------------------------------------------------------
     * T03 (1003): timer_half_cycle_phase — 6 records
     * --------------------------------------------------------------------- */
    n64p_checkpoint(&rec);
    for (uint32_t sub = 0u; sub < 6u; sub++) {
        zero_obs(&obs);
        probe_next_tc_case(&obs, 1003u, sub, 0u);
        /* aux = delta_phase_a, detail = delta_phase_b */
        n64p_record_discovery(&rec, 1003u, sub, obs.w0, obs.w1);
    }

    /* ---------------------------------------------------------------------
     * T04 (1004): cop2_swc2_word_lane — 4 records
     * --------------------------------------------------------------------- */
    for (uint32_t sub = 0u; sub < 2u; sub++) {
        n64p_checkpoint(&rec);
        zero_obs(&obs);
        probe_next_tc_case(&obs, 1004u, sub, 0u);
        uint32_t meta = ((obs.w3 & 0xFFu) << 8) | (obs.w2 & 0xFFu);
        n64p_record_discovery(&rec, 1004u, sub * 2u + 0u, obs.w0, meta);
        n64p_record_discovery(&rec, 1004u, sub * 2u + 1u, obs.w4, obs.w5);
    }

    /* ---------------------------------------------------------------------
     * T05 (1005): cop2_lwc2_cross_reg — 7 records
     * --------------------------------------------------------------------- */
    n64p_checkpoint(&rec);
    zero_obs(&obs);
    probe_next_tc_case(&obs, 1005u, 0u, 0u);
    n64p_record_discovery(&rec, 1005u, 0u, obs.w0, obs.w1); /* cause, exc_count */
    n64p_record_discovery(&rec, 1005u, 1u, obs.w2, obs.w3); /* DMFC2 $9 hi, lo */
    n64p_record_discovery(&rec, 1005u, 2u, obs.w4, obs.w5); /* DMFC2 $10 hi, lo */

    n64p_checkpoint(&rec);
    zero_obs(&obs);
    probe_next_tc_case(&obs, 1005u, 1u, 0u);
    n64p_record_discovery(&rec, 1005u, 3u, obs.w0, obs.w1); /* cause, exc_count */
    n64p_record_discovery(&rec, 1005u, 4u, obs.w2, obs.w3); /* DMFC2 $9 hi, lo */

    n64p_checkpoint(&rec);
    zero_obs(&obs);
    probe_next_tc_case(&obs, 1005u, 2u, 0u);
    {
        uint32_t which = 0u;
        if (obs.w2 != 0u) {
            if (obs.w1 == obs.w6) {
                which = 1u; /* trapped on LWC2 */
            } else if (obs.w1 == obs.w7) {
                which = 2u; /* trapped on SDC2 */
            } else {
                which = 3u; /* other EPC */
            }
        }
        uint32_t meta = (which << 16) | ((obs.w3 & 0xFFu) << 8) | (obs.w2 & 0xFFu);
        n64p_record_discovery(&rec, 1005u, 5u, obs.w0, meta);
        n64p_record_discovery(&rec, 1005u, 6u, obs.w4, obs.w5);
    }

    /* ---------------------------------------------------------------------
     * T06 (1006): cop2_unaligned_matrix — 5 subtests x 2 = 10 records
     * --------------------------------------------------------------------- */
    for (uint32_t sub = 0u; sub < 5u; sub++) {
        n64p_checkpoint(&rec);
        zero_obs(&obs);
        probe_next_tc_case(&obs, 1006u, sub, 0u);
        uint32_t bv_pre_ok = (obs.w5 == BADVADDR_SEED_ADDR) ? 1u : 0u;
        uint32_t meta = (bv_pre_ok << 16) | ((obs.w3 & 0xFFu) << 8) | (obs.w2 & 0xFFu);
        n64p_record_discovery(&rec, 1006u, sub * 2u + 0u, obs.w0, meta);
        n64p_record_discovery(&rec, 1006u, sub * 2u + 1u, obs.w4, obs.w1);
    }

    /* ---------------------------------------------------------------------
     * T07 (1007): cop2_reserved_ce_field — 3 opcodes x 2 = 6 records
     * --------------------------------------------------------------------- */
    for (uint32_t sub = 0u; sub < 3u; sub++) {
        n64p_checkpoint(&rec);
        zero_obs(&obs);
        probe_next_tc_case(&obs, 1007u, sub, 0u);
        uint32_t epc_match = (obs.w2 != 0u && obs.w1 == obs.w3) ? 1u : 0u;
        uint32_t ce_field  = (obs.w0 >> 28) & 3u;
        uint32_t detail = (epc_match << 16) | (ce_field << 8) | (obs.w2 & 0xFFu);
        n64p_record_discovery(&rec, 1007u, sub * 2u + 0u, obs.w0, obs.w1);
        n64p_record_discovery(&rec, 1007u, sub * 2u + 1u, obs.w4, detail);
    }

    n64p_finish(&rec);
}
