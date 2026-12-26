/*
 * Batch C (T12-T17) VR4300i & RCP timing / interlock / cache-op / exception
 * latency hardware differential probe driver (`next_tm.z64` and `next_tm-silent.z64`).
 *
 * Emits 44 N64P v1 records (<= 64):
 *   - Preflight 1081 (expected,  1 record):  Count advances across 8x NOP
 *   - T12 1012       (discovery, 5 records): Exception entry & ERET roundtrip latency
 *   - T13 1013       (discovery, 12 records): D-cache (7) & I-cache (5) CACHE op timing
 *   - T14 1014       (discovery, 5 records): Load hit/miss/uncached & 4/8-word SW burst
 *   - T15 1015       (discovery, 4 records): 16x untaken/taken BEQL vs BEQ timing
 *   - T16 1016       (discovery, 14 records): CPU/FPU interlocks (b2b vs +4 NOP)
 *   - T17 1017       (discovery, 3 records): DPC_CLOCK vs Count, DPC_CLOCK RO, RSP SLL loop
 *
 * Publishes an N64C checkpoint before every discovery group (no-op when SILENT_BUILD=1).
 * All measured assembly in `next_tm_asm.S` is 100% byte-identical between normal & silent.
 */
#include "../common/probe_common.h"

#define CAUSE_DETERMINISTIC_MASK 0xB000007Cu /* BD[31] | CE[29:28] | ExcCode[6:2] */

typedef struct {
    uint32_t val0;
    uint32_t val1;
    uint32_t val2;
    uint32_t val3;
} TmObs;

extern void probe_tm_case(TmObs *out, uint32_t case_id, uint32_t param);

static void zero_obs(TmObs *o) {
    o->val0 = 0u;
    o->val1 = 0u;
    o->val2 = 0u;
    o->val3 = 0u;
}

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
    N64PRecorder rec;
#if defined(SILENT_BUILD) && (SILENT_BUILD != 0)
    const char *label = "NEXT-TM-SILENT";
#else
    const char *label = "NEXT-TM";
#endif
    n64p_init(&rec, label, reset_type, ram_bytes, 1u);

    /* Preflight 1081 (expected): Count strictly advances across 8x NOP */
    {
        TmObs obs;
        zero_obs(&obs);
        probe_tm_case(&obs, 1081u, 0u);
        uint32_t advanced = (obs.val0 > 0u && obs.val0 < 0x10000u) ? 1u : 0u;
        if (n64p_record_expected(&rec, 1081u, 0u,
                                 1u, advanced, 0xFFFFFFFFu,
                                 obs.val0, obs.val1)) {
            return;
        }
    }

    /* T12 (id=1012, 5 records): Exception entry & ERET roundtrip latency */
    n64p_checkpoint(&rec);
    for (uint32_t p = 0u; p < 5u; p++) {
        TmObs obs;
        zero_obs(&obs);
        probe_tm_case(&obs, 1012u, p);
        uint32_t packed_deltas = ((obs.val0 & 0xFFFFu) << 16) | (obs.val1 & 0xFFFFu);
        uint32_t cause_meta = (obs.val2 & CAUSE_DETERMINISTIC_MASK) | ((obs.val3 & 0xFFu) << 8);
        n64p_record_discovery(&rec, 1012u, p, packed_deltas, cause_meta);
    }

    /* T13 (id=1013, 12 records): CACHE instruction timing (7 D-cache + 5 I-cache) */
    n64p_checkpoint(&rec);
    for (uint32_t p = 0u; p < 12u; p++) {
        TmObs obs;
        zero_obs(&obs);
        probe_tm_case(&obs, 1013u, p);
        uint32_t op_meta = ((obs.val2 & 0xFFu) << 16) | (obs.val1 & 0xFFFFu);
        n64p_record_discovery(&rec, 1013u, p, obs.val0, op_meta);
    }

    /* T14 (id=1014, 5 records): Load hit/miss/uncached & 4/8-word SW write-buffer burst */
    n64p_checkpoint(&rec);
    for (uint32_t p = 0u; p < 5u; p++) {
        TmObs obs;
        zero_obs(&obs);
        probe_tm_case(&obs, 1014u, p);
        uint32_t detail = (p < 3u)
            ? obs.val2
            : (((obs.val2 & 0xFFFFu) << 16) | (obs.val1 & 0xFFFFu));
        n64p_record_discovery(&rec, 1014u, p, obs.val0, detail);
    }

    /* T15 (id=1015, 4 records): 16x untaken/taken BEQL vs BEQ */
    n64p_checkpoint(&rec);
    for (uint32_t p = 0u; p < 4u; p++) {
        TmObs obs;
        zero_obs(&obs);
        probe_tm_case(&obs, 1015u, p);
        n64p_record_discovery(&rec, 1015u, p, obs.val0, obs.val2);
    }

    /* T16 (id=1016, 14 records): CPU & FPU register interlocks (b2b vs +4 NOP) */
    n64p_checkpoint(&rec);
    for (uint32_t p = 0u; p < 14u; p++) {
        TmObs obs;
        zero_obs(&obs);
        probe_tm_case(&obs, 1016u, p);
        n64p_record_discovery(&rec, 1016u, p, obs.val0, obs.val2);
    }

    /* T17 (id=1017, 3 records): RDP DPC_CLOCK & RSP 64-iter SLL loop timing */
    n64p_checkpoint(&rec);
    {
        /* param 0: DPC_CLOCK delta vs Count delta across 256-NOP loop */
        TmObs obs;
        zero_obs(&obs);
        probe_tm_case(&obs, 1017u, 0u);
        n64p_record_discovery(&rec, 1017u, 0u, obs.val0, obs.val1);

        /* param 1: DPC_CLOCK read-only write-ignored check */
        zero_obs(&obs);
        probe_tm_case(&obs, 1017u, 1u);
        n64p_record_discovery(&rec, 1017u, 1u, obs.val0, obs.val1);

        /* param 2: 64-iteration RSP SLL loop timed by CPU Count */
        zero_obs(&obs);
        probe_tm_case(&obs, 1017u, 2u);
        uint32_t rsp_detail = ((obs.val1 & 1u) << 31)
                            | ((obs.val2 & 0x3u) << 28)
                            | (obs.val3 & 0x0FFFFFFFu);
        n64p_record_discovery(&rec, 1017u, 2u, obs.val0, rsp_detail);
    }

    n64p_finish(&rec);
}
