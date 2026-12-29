"""Independent expected words for the cold, emulator-only SP/DP pair."""
ROWS = {
    1085: [0x53503031],
    1030: [0, 1, 0],  # SP semaphore test-and-set
    1031: [0x1357, 0x2468, 0x369A, 0x48BC, 0],  # strided RDRAM to DMEM, no IRQ
    1032: [0x7777, 0x1357, 0x2468, 0x7777, 0x7777, 0x369A, 0x48BC, 0x7777, 0],
    1033: [0x135E, 3, 0],  # RSP store, HALT + BROKE, no interrupt
    1034: [0x2470, 0x43, 1],  # same program with interrupt on BREAK
    1035: [0, 1, 0x400],  # pending SP raises IP2 only when unmasked
    1036: [0, 0, 1],  # clear SP interrupt, BROKE and interrupt-on-break
    1037: [1, 0x400, 0, 1],  # software SP interrupt, then mask it
    1038: [0x250088, 0x21, 0x20, 0x400],  # DP SyncFull with SP still pending
    1039: [1, 0, 0, 0],  # acknowledge DP, then SP, then clear DP mask
}
GROUP = (1085, 1030, [len(words) for words in ROWS.values()])
EXPECTED = {(case, i): value for case, words in ROWS.items() for i, value in enumerate(words)}
