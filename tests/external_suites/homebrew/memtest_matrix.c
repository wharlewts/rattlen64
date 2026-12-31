/* Bounded emulator diagnostic using the pinned upstream mem_test kernel. */
#include <libdragon.h>
#include <stdint.h>

enum { BANKS = 8, PATTERNS = 18, WORDS_PER_SLICE = 2048 };
extern uintptr_t mem_test(uint8_t *chunk, uint32_t test_pass, uint32_t seed);

static uint32_t sentinel(uint32_t seed, unsigned index)
{
    return seed ^ (0x9e3779b9u * (index + 1));
}

int main(void)
{
    unsigned errors = 0;
    debug_init_isviewer();
    rsp_init();

    for (unsigned bank = 0; bank < BANKS; bank++) {
        /* One 8 KiB test window midway through each 1 MiB bank. */
        volatile uint32_t *chunk =
            (volatile uint32_t *)(uintptr_t)(0xa0080000u + (bank << 20));
        for (unsigned pattern = 0; pattern < PATTERNS; pattern++) {
            uint32_t seed = 0x1337c0deu ^ (bank << 16) ^ pattern;
            unsigned restore_errors = 0;
            disable_interrupts();
            for (unsigned word = 0; word < WORDS_PER_SLICE; word++)
                chunk[word] = sentinel(seed, word);
            uintptr_t fail_address = mem_test((uint8_t *)chunk, pattern, seed);
            for (unsigned word = 0; word < WORDS_PER_SLICE; word++)
                restore_errors += chunk[word] != sentinel(seed, word);
            enable_interrupts();

            errors += (fail_address != 0) || (restore_errors != 0);
            debugf("RN64_MEMTEST_CASE bank=%u pattern=%u fail=%08lx restore=%u\n",
                bank, pattern, (unsigned long)fail_address, restore_errors);
        }
    }
    debugf("RN64_MEMTEST_DONE cases=%u bytes=%u failures=%u\n",
        BANKS * PATTERNS, BANKS * PATTERNS * WORDS_PER_SLICE * 4, errors);
    __asm__ volatile (".word 0x4200006c" ::: "memory");
    while (1) {}
}
