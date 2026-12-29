/*
 * Freestanding N64P v1 & N64C encoder and dual transport (EMUX XLOG + SC64 Cart SDRAM)
 * for rattlen64 hardware differential probes.
 *
 * Wire format is 100% compatible with PROTOCOL.md, n64-review/result.py, and
 * n64-review/checkpoint.py.
 */
#include "probe_common.h"

/* 5,176-byte aligned staging buffer in BSS (outside all measured probe regions) */
static uint32_t g_n64p_words[N64P_MAX_WORDS];

static int pi_wait_idle(void) {
    volatile uint32_t *pi_status = (volatile uint32_t *)PI_STATUS_ADDR;
    uint32_t spins = 400000u;
    while (((*pi_status) & PI_BUSY_MASK) != 0u && spins > 0u) {
        spins--;
    }
    return spins > 0u;
}

static int pi_get(uint32_t base, uint32_t word_idx, uint32_t *out) {
    if (!pi_wait_idle()) {
        return 0;
    }
    volatile uint32_t *p = (volatile uint32_t *)(uintptr_t)base;
    *out = p[word_idx];
    return 1;
}

static int pi_put(uint32_t base, uint32_t word_idx, uint32_t val) {
    if (!pi_wait_idle()) {
        return 0;
    }
    volatile uint32_t *p = (volatile uint32_t *)(uintptr_t)base;
    p[word_idx] = val;
    return 1;
}

/* Reflected IEEE 802.3 CRC-32 over big-endian 32-bit word (matches Python zlib.crc32) */
static uint32_t crc32_update_be32(uint32_t crc, uint32_t w) {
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

static void emit_emux_lines(uint32_t total_words, uint32_t flags) {
    static const char hex[] = "0123456789abcdef";
    char line[80]; /* "N64P " (5) + 8*8 (64) + "\n" (1) = 70 bytes */
    uint32_t idx = 0u;

    while (idx < total_words) {
        uint32_t chunk = total_words - idx;
        if (chunk > 8u) {
            chunk = 8u;
        }
        uint32_t pos = 0u;
        line[pos++] = 'N';
        line[pos++] = '6';
        line[pos++] = '4';
        line[pos++] = (flags == N64P_FLAG_CHECKPOINT) ? 'C' : 'P';
        line[pos++] = ' ';
        for (uint32_t k = 0u; k < chunk; k++) {
            uint32_t w = g_n64p_words[idx + k];
            for (int shift = 28; shift >= 0; shift -= 4) {
                line[pos++] = hex[(w >> (uint32_t)shift) & 0xFu];
            }
        }
        line[pos++] = '\n';
        probe_emux_xlog(line, pos);
        idx += chunk;
    }
}

static uint32_t publish_cart_sdram(const N64PRecorder *rec,
                                   uint32_t total_words,
                                   uint32_t flags) {
    /* Refuse cart write if host nonce is zero */
    if ((rec->nonce_hi | rec->nonce_lo) == 0u) {
        return 0u;
    }

    uint32_t base = SC64_FINAL_BASE;
    if (flags == N64P_FLAG_CHECKPOINT) {
        base = ((rec->count & 1u) == 0u) ? SC64_CP_EVEN_BASE : SC64_CP_ODD_BASE;
    }

    /* 1. Invalidate magic first */
    if (!pi_put(base, 0u, 0u)) {
        return 0u;
    }

    /* 2. Write body + trailer words [1 .. total_words - 1] */
    for (uint32_t i = 1u; i < total_words; i++) {
        if (!pi_put(base, i, g_n64p_words[i])) {
            return 0u;
        }
    }

    /* 3. Drain transient cart write latch */
    uint32_t dummy = 0u;
    if (!pi_get(base, 0u, &dummy)) {
        return 0u;
    }

    /* 4. Readback-verify every word [1 .. total_words - 1] before committing magic */
    for (uint32_t i = 1u; i < total_words; i++) {
        uint32_t rb = 0u;
        if (!pi_get(base, i, &rb) || rb != g_n64p_words[i]) {
            return 0u;
        }
    }

    /* 5. Commit magic LAST and verify readback */
    if (!pi_put(base, 0u, N64P_MAGIC)) {
        return 0u;
    }
    uint32_t magic_rb = 0u;
    if (!pi_get(base, 0u, &magic_rb) || magic_rb != N64P_MAGIC) {
        return 0u;
    }
    return 1u;
}

static void publish_block(N64PRecorder *rec, uint32_t flags) {
    uint32_t body_words = N64P_HEADER_WORDS + rec->count * N64P_RECORD_WORDS;
    uint32_t total_words = body_words + N64P_TRAILER_WORDS;
    uint32_t byte_len = total_words * 4u;

    g_n64p_words[0]  = N64P_MAGIC;
    g_n64p_words[1]  = N64P_VERSION;
    g_n64p_words[2]  = byte_len;
    g_n64p_words[3]  = rec->nonce_hi;
    g_n64p_words[4]  = rec->nonce_lo;
    g_n64p_words[5]  = rec->reset_type;
    g_n64p_words[6]  = rec->ram_bytes;
    g_n64p_words[7]  = rec->count;
    g_n64p_words[8]  = rec->dropped;
    g_n64p_words[9]  = rec->count + 1u;
    g_n64p_words[10] = flags;
    g_n64p_words[11] = 0u;

    g_n64p_words[body_words + 0u] = N64P_END_MAGIC;

    uint32_t crc = 0xFFFFFFFFu;
    for (uint32_t i = 0u; i < body_words + 1u; i++) {
        crc = crc32_update_be32(crc, g_n64p_words[i]);
    }
    crc ^= 0xFFFFFFFFu;
    g_n64p_words[body_words + 1u] = crc;

    if (rec->emux_caps != 0u) {
        emit_emux_lines(total_words, flags);
        rec->cart_publish_ok = 1u;
    } else {
        rec->cart_publish_ok = publish_cart_sdram(rec, total_words, flags);
    }
}

void n64p_init(N64PRecorder *rec,
               const char *profile_name,
               uint32_t reset_type,
               uint32_t ram_bytes,
               uint32_t fail_fast) {
    uint32_t nhi = 0u;
    uint32_t nlo = 0u;
    (void)pi_get(SC64_NONCE_HI_ADDR, 0u, &nhi);
    (void)pi_get(SC64_NONCE_LO_ADDR, 0u, &nlo);

    rec->nonce_hi = nhi;
    rec->nonce_lo = nlo;
    rec->reset_type = reset_type;
    rec->ram_bytes = ram_bytes;
    rec->emux_caps = probe_emux_detect();
    rec->count = 0u;
    rec->dropped = 0u;
    rec->failed_count = 0u;
    rec->fail_fast = fail_fast;
    rec->halted_on_mismatch = 0u;
    rec->cart_publish_ok = 0u;
    rec->profile_name = profile_name;

    for (uint32_t i = 0u; i < N64P_MAX_WORDS; i++) {
        g_n64p_words[i] = 0u;
    }

    vi_screen_init(profile_name, nhi, nlo, reset_type, ram_bytes);
    vi_screen_update_counts(0u, 0u, 0u);
}

static void append_record(N64PRecorder *rec,
                          uint32_t case_id,
                          uint32_t param_idx,
                          uint32_t failed,
                          uint32_t expected,
                          uint32_t observed,
                          uint32_t aux,
                          uint32_t detail) {
    if (rec->count >= N64P_MAX_RECORDS) {
        rec->dropped++;
        return;
    }
    uint32_t base = N64P_HEADER_WORDS + rec->count * N64P_RECORD_WORDS;
    uint32_t seq = rec->count + 1u;

    g_n64p_words[base + 0u] = seq;
    g_n64p_words[base + 1u] = case_id;
    g_n64p_words[base + 2u] = param_idx;
    g_n64p_words[base + 3u] = failed;
    g_n64p_words[base + 4u] = expected;
    g_n64p_words[base + 5u] = observed;
    g_n64p_words[base + 6u] = aux;
    g_n64p_words[base + 7u] = detail;
    g_n64p_words[base + 8u] = rec->nonce_hi;
    g_n64p_words[base + 9u] = rec->nonce_lo;

    rec->count++;
    if (failed != 0u) {
        rec->failed_count++;
    }
    vi_screen_update_counts(rec->count, rec->count - rec->failed_count, rec->failed_count);
}

int n64p_record_expected(N64PRecorder *rec,
                         uint32_t case_id,
                         uint32_t param_idx,
                         uint32_t expected,
                         uint32_t observed,
                         uint32_t mask,
                         uint32_t aux,
                         uint32_t detail) {
    uint32_t exp_m = expected & mask;
    uint32_t obs_m = observed & mask;
#ifdef N64P_OBSERVE
    /* Lab-only full observation. Host compares each aux word to its own
     * prediction and checks the guest prediction independently in detail. */
    (void)aux;
    (void)detail;
    n64p_record_discovery(rec, case_id, param_idx, obs_m, exp_m);
    return 0;
#else
    uint32_t failed = (obs_m != exp_m) ? 1u : 0u;

    append_record(rec, case_id, param_idx, failed, exp_m, obs_m, aux, detail);

    if (failed != 0u && rec->fail_fast != 0u) {
        rec->halted_on_mismatch = 1u;
        vi_screen_show_mismatch(case_id, param_idx, exp_m, obs_m, aux, detail);
        publish_block(rec, N64P_FLAG_FINAL);
        return 1;
    }
    return 0;
#endif
}

void n64p_record_discovery(N64PRecorder *rec,
                           uint32_t case_id,
                           uint32_t param_idx,
                           uint32_t aux,
                           uint32_t detail) {
    append_record(rec, case_id, param_idx, 0u, 0u, 0u, aux, detail);
}

void n64p_checkpoint(N64PRecorder *rec) {
#if defined(SILENT_BUILD) && (SILENT_BUILD != 0)
    (void)rec;
#else
    if (rec->count == 0u) {
        return;
    }
    publish_block(rec, N64P_FLAG_CHECKPOINT);
#endif
}

void n64p_finish(N64PRecorder *rec) {
    if (rec->halted_on_mismatch != 0u) {
        return;
    }
    publish_block(rec, N64P_FLAG_FINAL);
    vi_screen_show_done(rec->count,
                        rec->count - rec->failed_count,
                        rec->failed_count,
                        rec->cart_publish_ok);
}
