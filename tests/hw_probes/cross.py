"""IP2 work × I-line controls. See docs/validation/ip2-predictions.md."""
from phase import TRIALS

GROUP = (1406, 1400, [1] + [20] * len(TRIALS))
EXPECTED = {(1406, 0): 0x43525331}
EXPECTED.update({(cid, i): 0x201 for cid in range(1400, 1406) for i in range(20)})

# NOP count relative to the path entering at byte 48, then line numbers
# relative to the 32-byte line containing the mask write.
EXTRA = (0, 1, 2, 0)
INVALIDATE = ((), (0,), (1,), (2,), (0, 1, 2))


def pcs(cid, index):
    if not 1400 <= cid <= 1405 or not 0 <= index < 20:
        raise ValueError("unknown cross trial")
    base, gap, offset = TRIALS[cid - 1400]
    store = base + 64 + offset
    return store, store + 4 * (gap + 1)
