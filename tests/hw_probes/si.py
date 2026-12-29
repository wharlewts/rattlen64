"""Cold emulator SI words for a synthetic neutral controller on port zero."""

# SI IRQ set and idle, MI SI pending, then both clear after acknowledgement.
IRQ = (0x1000, 2, 0, 0)
TAIL = tuple(0x13570000 + i for i in range(3, 15)) + (0x13570000,)
GUARDS = (0x1122, 0x3344)
WORDS = {
    1089: (0x53493031, 0, 0),
    1090: IRQ, 1091: IRQ,
    1092: (0xff010300, 0x050002fe, 0x13570002, *TAIL),
    1093: GUARDS,
    1094: (0xff010300, 0xa5a5a5fe, 0x13570001),
    1095: IRQ, 1096: IRQ,
    1097: (0xff010401, 0, 0xfe570002, *TAIL),
    1098: GUARDS,
    1099: (0xff010401, 0xa5a5a5a5, 0x13570001),
}
GROUP = (1089, 1090, [len(words) for words in WORDS.values()])
EXPECTED = {(cid, i): word for cid, words in WORDS.items() for i, word in enumerate(words)}


def predicted(cid, i, word, fixture):
    if fixture in ("pak", "both") and (cid, i) == (1092, 1):
        return 0x050001fe
    if fixture in ("sticky", "both"):
        if (cid, i) == (1089, 1) or (cid in (1090, 1091, 1095, 1096) and i in (0, 2)):
            return word | 8
    return word
