/*
 * Shared freestanding definitions for rattlen64 hardware differential probes.
 * 100% N64P v1 & N64C wire-compatible with PROTOCOL.md and n64-review/result.py.
 */
#ifndef RATTLEN64_HW_PROBES_COMMON_H
#define RATTLEN64_HW_PROBES_COMMON_H

#include <stdint.h>

/* N64P v1 wire constants */
#define N64P_MAGIC              0x4E363450u /* "N64P" */
#define N64P_VERSION            1u
#define N64P_END_MAGIC          0x454E4421u /* "END!" */
#define N64P_MAX_RECORDS        128u
#define N64P_HEADER_WORDS       12u
#define N64P_RECORD_WORDS       10u
#define N64P_TRAILER_WORDS      2u
#define N64P_MAX_WORDS          (N64P_HEADER_WORDS + N64P_MAX_RECORDS * N64P_RECORD_WORDS + N64P_TRAILER_WORDS) /* 1294 words = 5176 B */

#define N64P_FLAG_FINAL         0u
#define N64P_FLAG_CHECKPOINT    1u

/* Hardware / cart / uncached fixed addresses */
#define PI_STATUS_ADDR          0xA4600010u
#define PI_BUSY_MASK            0x00000003u

#define SC64_NONCE_HI_ADDR      0xB3F00FC0u
#define SC64_NONCE_LO_ADDR      0xB3F00FC4u
#define SC64_FINAL_BASE         0xB3000000u
#define SC64_CP_EVEN_BASE       0xB3002000u
#define SC64_CP_ODD_BASE        0xB3004000u

#define EXCDIAG_ADDR            0xA03FE800u
#define COP2_BUF_ADDR           0xA03FD000u
#define VI_FB_ADDR              0xA0100000u

/* Uncached exception diagnostic struct mapped at 0xA03F_E800 (16 words) */
typedef struct {
    uint32_t exc_count;      /* +0x00 */
    uint32_t max_exc;        /* +0x04 */
    uint32_t recovery_pc;    /* +0x08 */
    uint32_t first_cause;    /* +0x0C */
    uint32_t first_epc;      /* +0x10 */
    uint32_t first_status;   /* +0x14 */
    uint32_t first_badvaddr; /* +0x18 */
    uint32_t first_count;    /* +0x1C */
    uint32_t last_cause;     /* +0x20 */
    uint32_t last_epc;       /* +0x24 */
    uint32_t last_status;    /* +0x28 */
    uint32_t last_badvaddr;  /* +0x2C */
    uint32_t last_count;     /* +0x30 */
    uint32_t overflowed;     /* +0x34 */
    uint32_t reserved0;      /* +0x38 */
    uint32_t reserved1;      /* +0x3C */
} ExcDiag;

/* Low-level assembly helpers (common/exc_handler.S) */
extern uint32_t probe_emux_detect(void);
extern void probe_emux_xlog(const char *ptr, uint32_t len);
extern void probe_emux_exit(void);
extern uint32_t probe_read_count(void);
extern uint32_t probe_read_compare(void);
extern void probe_write_compare(uint32_t val);
extern uint32_t probe_read_cause(void);
extern uint32_t probe_read_status(void);

/* Entry point implemented by each probe profile */
void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes);

/* N64P v1 / N64C recorder & transport API (common/n64p.c) */
typedef struct {
    uint32_t nonce_hi;
    uint32_t nonce_lo;
    uint32_t reset_type;
    uint32_t ram_bytes;
    uint32_t emux_caps;
    uint32_t count;
    uint32_t dropped;
    uint32_t failed_count;
    uint32_t fail_fast;
    uint32_t halted_on_mismatch;
    uint32_t cart_publish_ok;
    const char *profile_name;
} N64PRecorder;

void n64p_init(N64PRecorder *rec,
               const char *profile_name,
               uint32_t reset_type,
               uint32_t ram_bytes,
               uint32_t fail_fast);

/* Record an asserted ("expected") case.
 * Enforces n64-review/result.py invariant: when failed == 0, expected == observed.
 * Stores (expected & mask) and (observed & mask) in expected/observed fields,
 * and caller-supplied raw/contextual values in aux/detail.
 * Returns 1 if fail-fast triggered (caller must stop immediately), 0 otherwise. */
int n64p_record_expected(N64PRecorder *rec,
                         uint32_t case_id,
                         uint32_t param_idx,
                         uint32_t expected,
                         uint32_t observed,
                         uint32_t mask,
                         uint32_t aux,
                         uint32_t detail);

/* Record a "discovery" observation (unverified hardware behavior).
 * Sets expected=0, observed=0, failed=0, and stores architectural values in aux/detail. */
void n64p_record_discovery(N64PRecorder *rec,
                           uint32_t case_id,
                           uint32_t param_idx,
                           uint32_t aux,
                           uint32_t detail);

/* Publish N64C checkpoint (flags=1). No-op when SILENT_BUILD=1 or count == 0. */
void n64p_checkpoint(N64PRecorder *rec);

/* Commit final N64P block (flags=0). Updates VI screen (unless SILENT_BUILD=1). */
void n64p_finish(N64PRecorder *rec);

/* Minimal 320x240 RGBA16 NTSC VI display API (common/vi_screen.c) */
void vi_screen_init(const char *profile_name,
                    uint32_t nonce_hi,
                    uint32_t nonce_lo,
                    uint32_t reset_type,
                    uint32_t ram_bytes);
void vi_screen_update_counts(uint32_t total, uint32_t passed, uint32_t failed);
void vi_screen_show_mismatch(uint32_t case_id,
                             uint32_t param_idx,
                             uint32_t expected,
                             uint32_t observed,
                             uint32_t aux,
                             uint32_t detail);
void vi_screen_show_done(uint32_t total, uint32_t passed, uint32_t failed, uint32_t cart_ok);

#endif /* RATTLEN64_HW_PROBES_COMMON_H */
