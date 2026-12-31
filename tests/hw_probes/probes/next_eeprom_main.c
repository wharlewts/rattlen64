/* EEPROM discovery via real SI write and read DMA. Requires scratch media. */
#include "../common/probe_common.h"

#define SI ((volatile uint32_t *)0xA4800000u)
#define PIF_RAM 0x1FC007C0u
#define FRAME_PA 0x00250000u
#define FRAME ((volatile uint8_t *)(0xA0000000u | FRAME_PA))
#define COUNT_PER_MS 46875u
#define TRANSFER_TIMEOUT COUNT_PER_MS
#define SCRATCH_BLOCK 63u
#define ALIAS_BLOCK 127u

struct Reply {
    uint32_t elapsed;
    uint8_t rx;
    uint8_t bytes[8];
};

static int wait_si(void) {
    const uint32_t start = probe_read_count();
    while ((SI[6] & 3u) != 0) {
        if (probe_read_count() - start >= TRANSFER_TIMEOUT) return 0;
    }
    SI[6] = 0;
    return 1;
}

static int exchange(uint8_t cmd, uint8_t block, const uint8_t *data,
                    uint32_t start, struct Reply *reply) {
    const uint8_t tx = cmd == 0 ? 1 : (cmd == 4 ? 2 : 10);
    const uint8_t rx = cmd == 0 ? 3 : (cmd == 4 ? 8 : 1);

    for (uint32_t i = 0; i < 64; ++i) FRAME[i] = 0xa5;
    for (uint32_t i = 0; i < 4; ++i) FRAME[i] = 0;
    FRAME[4] = tx;
    FRAME[5] = rx;
    FRAME[6] = cmd;
    if (tx >= 2) FRAME[7] = block;
    if (cmd == 5) {
        for (uint32_t i = 0; i < 8; ++i) FRAME[8 + i] = data[i];
    }
    FRAME[6 + tx + rx] = 0xfe;
    FRAME[63] = 1;

    __asm__ volatile("sync" ::: "memory");
    SI[0] = FRAME_PA;
    SI[4] = PIF_RAM;
    if (!wait_si()) return 0;
    SI[0] = FRAME_PA;
    SI[1] = PIF_RAM;
    if (!wait_si()) return 0;
    reply->elapsed = probe_read_count() - start;
    reply->rx = FRAME[5];
    for (uint32_t i = 0; i < 8; ++i) {
        reply->bytes[i] = i < rx ? FRAME[6 + tx + i] : 0;
    }
    return 1;
}

static uint32_t word(const uint8_t *bytes) {
    return ((uint32_t)bytes[0] << 24) | ((uint32_t)bytes[1] << 16)
         | ((uint32_t)bytes[2] << 8) | bytes[3];
}

void probe_main(uint32_t boot_status, uint32_t reset_type, uint32_t ram_bytes) {
    (void)boot_status;
#ifdef SILENT_BUILD
    const char *label = "NEXT-EEPROM-SILENT";
#else
    const char *label = "NEXT-EEPROM";
#endif
    N64PRecorder rec;
    n64p_init(&rec, label, reset_type, ram_bytes, 0);
    static const uint8_t first[8] = {0x11, 0x23, 0x35, 0x47, 0x59, 0x6b, 0x7d, 0x8f};
    static const uint8_t second[8] = {0xbd, 0x73, 0x19, 0x42, 0xe8, 0x6d, 0x95, 0xcf};
    static const uint32_t gaps[] = {0, 1, 2, 4, 6, 8, 16, 32, 50};
    struct Reply reply[8 + sizeof(gaps) / sizeof(gaps[0])];
    uint32_t captured = 0;
    uint32_t start = probe_read_count();
    uint32_t stop_reason = 1; /* An SI transfer timed out. */

    if (!exchange(0, 0, 0, start, &reply[captured])) goto finish;
    ++captured;
    if (reply[0].rx != 3 || reply[0].bytes[0] != 0 ||
        (reply[0].bytes[1] != 0x80 && reply[0].bytes[1] != 0xc0)) {
        stop_reason = 2; /* Absent or unrecognized device. No write issued. */
        goto finish;
    }
    if ((reply[0].bytes[2] & 0x80) != 0) {
        stop_reason = 3; /* Initial device was busy. No write issued. */
        goto finish;
    }
    if (!exchange(4, ALIAS_BLOCK, 0, start, &reply[captured])) goto finish;
    ++captured;
    if (!exchange(5, SCRATCH_BLOCK, first, start, &reply[captured])) goto finish;
    ++captured;

    start = probe_read_count();
    if (!exchange(0, 0, 0, start, &reply[captured])) goto finish;
    ++captured;
    if (!exchange(4, SCRATCH_BLOCK, 0, start, &reply[captured])) goto finish;
    ++captured;
    if (!exchange(5, SCRATCH_BLOCK, second, start, &reply[captured])) goto finish;
    ++captured;
    for (uint32_t i = 0; i < sizeof(gaps) / sizeof(gaps[0]); ++i) {
        while (probe_read_count() - start < gaps[i] * COUNT_PER_MS) {}
        if (!exchange(0, 0, 0, start, &reply[captured])) goto finish;
        ++captured;
    }
    if ((reply[captured - 1].bytes[2] & 0x80) != 0) {
        stop_reason = 4; /* The ready deadline expired. */
        goto finish;
    }
    if (!exchange(4, SCRATCH_BLOCK, 0, start, &reply[captured])) goto finish;
    ++captured;
    if (!exchange(4, ALIAS_BLOCK, 0, start, &reply[captured])) goto finish;
    ++captured;
    stop_reason = 0;

finish:
    n64p_record_discovery(&rec, 1530, 0, stop_reason, captured);
    for (uint32_t i = 0; i < captured; ++i) {
        n64p_record_discovery(&rec, 1531, i, reply[i].elapsed, reply[i].rx);
    }
    for (uint32_t i = 0; i < captured; ++i) {
        n64p_record_discovery(&rec, 1532, i, word(reply[i].bytes), word(reply[i].bytes + 4));
    }
    n64p_finish(&rec);
}
