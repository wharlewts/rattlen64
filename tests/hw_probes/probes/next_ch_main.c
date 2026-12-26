/*
 * Batch B (T08-T11) hardware differential probe driver
 * (`next_ch.z64` and `next_ch-silent.z64`).
 *
 * Emits 33 N64P v1 records (<= 64):
 *   - Case 1080 (expected,   1 record):  SYSCALL exception preflight control
 *   - Case 1008 (discovery,  3 records): T08 `cycle_ctc1_ce_pipeline`
 *                                        CTC1 FPE followed by NOP / MFC1 / MFC2
 *   - Case 1009 (discovery, 16 records): T09 `icache_smc_pipeline`
 *                                        Self-modifying code at 0x8021_0000:
 *                                          param 0..3:  (a) KSEG1 no-flush +5..+8
 *                                          param 4..7:  (b) KSEG0 CACHE 0x19 +5..+8
 *                                          param 8..11: (c) KSEG0 CACHE 0x19+0x10 +5..+8
 *                                          param 12..13:(d) branch delay-slot next/same line
 *                                          param 14..15:(a-ctrl) KSEG0 no-flush +5, +8
 *   - Case 1010 (discovery,  4 records): T10 `hazard_sw_intr_window`
 *                                        MTC0 Cause=IP0 -> 0, 1, 2, 4 NOPs -> MTC0 Cause=0
 *   - Case 1011 (discovery,  9 records): T11 `hazard_random_wired_early`
 *                                        Wired=20 (0,1,2,5,10 NOPs) & Wired=0 (0,1,5,10 NOPs)
 *
 * Publishes an N64C checkpoint before every discovery case (no-op in -DSILENT_BUILD=1).
 * All measured assembly in `next_ch_asm.S` is 100% byte-identical between normal & silent.
 */
#include "../common/probe_common.h"

#define CAUSE_CHECK_MASK 0xB000007Cu /* BD[31] | CE[29:28] | ExcCode[6:2] */

typedef struct {
    uint32_t val;
    uint32_t aux;
    uint32_t exc_count;
    uint32_t first_cause;
    uint32_t first_epc;
    uint32_t first_status;
    uint32_t base_pc;
    uint32_t extra;
} NextChObs;

extern void probe_next_ch_case(NextChObs *out, uint32_t case_id, uint32_t param);

static void zero_obs(NextChObs *o) {
    o->val = 0u;
    o->aux = 0u;
    o->exc_count = 0u;
    o->first_cause = 0u;
    o->first_epc = 0u;
    o->first_status = 0u;
    o->base_pc = 0u;
    o->extra = 0u;
}

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
#if defined(SILENT_BUILD) && (SILENT_BUILD != 0)
    const char *label = "NEXT-CH-SILENT";
#else
    const char *label = "NEXT-CH";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);

    /* Case 1080: Preflight control — SYSCALL (ExcCode=8 -> 0x00000020) */
    {
        NextChObs obs;
        zero_obs(&obs);
        probe_next_ch_case(&obs, 1080u, 0u);
        uint32_t epc_match = (obs.first_epc == obs.base_pc && obs.exc_count == 1u) ? 1u : 0u;
        uint32_t packed_obs = (obs.first_cause & CAUSE_CHECK_MASK) | epc_match;
        if (n64p_record_expected(&rec, 1080u, 0u,
                                 0x00000021u, packed_obs, 0xB000007Du,
                                 obs.exc_count, obs.first_epc)) {
            return;
        }
    }

    /* T08 (Case 1008): cycle_ctc1_ce_pipeline
     *   param 0: CTC1 -> NOP
     *   param 1: CTC1 -> MFC1 $t0, $f0
     *   param 2: CTC1 -> MFC2 $t0, $9 (CU2=1)
     *   aux    = first_cause (raw CP0 Cause; CE is bits 29:28, ExcCode is 6:2)
     *   detail = (exc_count << 16) | ((first_epc - ctc1_pc) & 0xFFFF) (0xFFFF if exc_count==0) */
    n64p_checkpoint(&rec);
    for (uint32_t p = 0u; p < 3u; p++) {
        NextChObs obs;
        zero_obs(&obs);
        probe_next_ch_case(&obs, 1008u, p);
        uint32_t epc_delta = (obs.exc_count > 0u)
                           ? ((obs.first_epc - obs.base_pc) & 0xFFFFu)
                           : 0xFFFFu;
        uint32_t detail = ((obs.exc_count & 0xFFFFu) << 16) | epc_delta;
        n64p_record_discovery(&rec, 1008u, p, obs.first_cause, detail);
    }

    /* T09 (Case 1009): icache_smc_pipeline
     *   param 0..15: self-modifying code variants at 0x8021_0000
     *   aux    = returned $v0 (0x1111 stale vs 0x2222 modified)
     *   detail = post-call uncached RDRAM target word (0x34021111 vs 0x34022222) */
    n64p_checkpoint(&rec);
    for (uint32_t p = 0u; p < 16u; p++) {
        NextChObs obs;
        zero_obs(&obs);
        probe_next_ch_case(&obs, 1009u, p);
        n64p_record_discovery(&rec, 1009u, p, obs.val, obs.aux);
    }

    /* T10 (Case 1010): hazard_sw_intr_window
     *   param 0..3: 0, 1, 2, 4 NOPs between MTC0 Cause=0x0100 and MTC0 Cause=0
     *   aux    = (exc_count << 16) | ((first_epc - mtc0_pc) & 0xFFFF) (0xFFFF if no exc)
     *   detail = first_cause (raw CP0 Cause; IP0=0x0100, ExcCode=0 if Int fired) */
    n64p_checkpoint(&rec);
    for (uint32_t p = 0u; p < 4u; p++) {
        NextChObs obs;
        zero_obs(&obs);
        probe_next_ch_case(&obs, 1010u, p);
        uint32_t epc_delta = (obs.exc_count > 0u)
                           ? ((obs.first_epc - obs.base_pc) & 0xFFFFu)
                           : 0xFFFFu;
        uint32_t summary = ((obs.exc_count & 0xFFFFu) << 16) | epc_delta;
        n64p_record_discovery(&rec, 1010u, p, summary, obs.first_cause);
    }

    /* T11 (Case 1011): hazard_random_wired_early
     *   param 0..4: Wired=20, nops = 0, 1, 2, 5, 10
     *   param 5..8: Wired=0,  nops = 0, 1, 5, 10
     *   aux    = r_early (raw CP0 Random readback after N NOPs)
     *   detail = (wired << 24) | (nops << 16) | (dec_from_31 << 8) | r_next */
    n64p_checkpoint(&rec);
    for (uint32_t p = 0u; p < 9u; p++) {
        NextChObs obs;
        zero_obs(&obs);
        probe_next_ch_case(&obs, 1011u, p);
        uint32_t r_early = obs.val & 0x1Fu;
        uint32_t r_next  = obs.aux & 0x1Fu;
        uint32_t wired   = obs.base_pc & 0x1Fu;
        uint32_t nops    = obs.extra & 0xFFu;
        uint32_t dec_from_31 = (31u >= r_early) ? (31u - r_early) : 0xFFu;
        uint32_t packed  = (wired << 24) | (nops << 16) | ((dec_from_31 & 0xFFu) << 8) | r_next;
        n64p_record_discovery(&rec, 1011u, p, r_early, packed);
    }

    n64p_finish(&rec);
}
