"""Raw N64P register expectations for the paired next_fp emulator probes."""

WORDS = {
    1084: [0x0A00],  # FCR0
    1024: [0x40600000, 0xBF000000, 0x40400000, 0x3F400000, 0x40000000, 0],
    1025: [0xC0E00000, 0xC01C0000, 0, 0xFFFFFFF9, 0x3FF80000, 0x3FC00000],
    1026: [0x00800000, 0, 0x00800000, 0],
    1027: [0x80000000, 0, 0x80000000, 0x80000000, 0x80000000],
    1028: [2, 0x1004, 2, 0x1005, 3, 0x1006, 2, 0x1007, 0x7F800000, 0x8020, 0x20, 0],
    1029: [0, 0x70001234, 0, 0x300, 0],
}
GROUP = (1084, 1024, [len(words) for words in WORDS.values()])
EXPECTED = {(cid, i): word for cid, words in WORDS.items() for i, word in enumerate(words)}
