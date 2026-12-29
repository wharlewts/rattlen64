"""SDK 5.2 rcp.htm 609–658. Third write while full is a model prediction."""
from ai import BUSY, FULL, IRQ

WORDS = {
    1126: (0, 0),
    1250: (0, BUSY, BUSY, BUSY | FULL, BUSY | FULL, 0),
    1251: (BUSY, 0, IRQ, 0),
    1252: (0, IRQ, 0, 0),
}
GROUP = (1126, 1250, [len(row) for row in WORDS.values()])
EXPECTED = {(cid, i): w for cid, words in WORDS.items() for i, w in enumerate(words)}
