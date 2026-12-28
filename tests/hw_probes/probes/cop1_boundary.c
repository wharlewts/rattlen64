#include "../common/probe_common.h"
#include "operation.h"

extern void run_operation(uint32_t *, uint32_t *, uint32_t);
extern char operation_site[];
typedef struct { uint32_t a, lo, b, low, fcsr; } Case;
#include "packets.h"

void probe_main(uint32_t status, uint32_t reset, uint32_t ram) {
    (void)status;
    N64PRecorder rec;
    /* All five captures shared this tag. Identify the variant by ROM digest. */
    n64p_init(&rec, "CVTWD", reset, ram, 1);
    volatile ExcDiag *d = (volatile ExcDiag *)0xa03fe800;
    for (unsigned i = 0; i < sizeof(cases) / sizeof(Case); i++) {
        const Case *p = &cases[i];
        uint32_t in[4] __attribute__((aligned(8))) = {p->a, p->lo, p->b, p->low};
        uint32_t out[4] __attribute__((aligned(8))) = {0, 0, 0, 0x2178abcd};
        d->exc_count = 0;
        d->first_cause = 0;
        d->first_epc = 0;
        d->max_exc = 1;
        d->overflowed = 0;
        d->recovery_pc = 0;
        run_operation(in, out, p->fcsr);
        unsigned id = 3200 + i;
        if (n64p_record_expected(&rec, id, 0, 0, (out[3] ^ 0x2178abcd) | d->overflowed,
                                 0xffffffff, 0, 0)) return;
#if MULTIPLY
        n64p_record_discovery(&rec, id, 1, out[0], out[1]);
        n64p_record_discovery(&rec, id, 2, out[2], d->first_cause);
        n64p_record_discovery(&rec, id, 3, d->exc_count, d->first_epc);
#else
        n64p_record_discovery(&rec, id, 1, out[0], d->exc_count);
        n64p_record_discovery(&rec, id, 2, out[2], d->first_cause);
        n64p_record_discovery(&rec, id, 3, d->first_epc, (uint32_t)operation_site);
#endif
    }
    n64p_finish(&rec);
}
