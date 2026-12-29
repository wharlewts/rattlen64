"""AI double buffering, status and interrupt. SDK 5.2 rcp.htm lines 448, 609–658."""
BUSY = 1 << 30
FULL = (1 << 31) | 1
IRQ = 1 << 2
WORDS = {
    1124: (0, 0),
    1160: (0, BUSY, BUSY, BUSY | FULL, 0),
    1161: (0, IRQ, 0, 0),
}
GROUP = (1124, 1160, [len(v) for v in WORDS.values()])
EXPECTED = {(cid, i): w for cid, words in WORDS.items() for i, w in enumerate(words)}
