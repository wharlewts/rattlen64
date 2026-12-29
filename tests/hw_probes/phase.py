"""IP2 timing discovery with fixed SW and MFC0 PCs and selected I-line misses.

Rows 0..5 invalidate the entire trial, no lines, the SW line, the following
line, the second following line, then all three of those lines. Rows 6..9
use resident instructions with 0, 1, 2, 0 extra pre-store NOPs respectively
relative to row 6. A jump occurs after the SP read in all rows. The packed
IP2 and MI fields match gap.py. Elapsed time and clock phase UNPINNED.
"""
# Trial base PC, NOP gap after SW, SW offset in its 32-byte line.
TRIALS = (
    (0x80002000, 3, 8),
    (0x80002500, 4, 8),
    (0x800014C0, 6, 28),
    (0x80001740, 7, 28),
    (0x80001D80, 11, 8),
    (0x80001EC0, 11, 28),
)
GROUP = (1346, 1340, [1] + [10]*len(TRIALS))
EXPECTED = {(1346, 0): 0x50485331}
EXPECTED.update({(cid, index): 0x201 for cid in range(1340, 1346) for index in range(10)})


def pcs(cid, index):
    if not 1340 <= cid <= 1345 or not 0 <= index < 10:
        raise ValueError("unknown phase trial")
    base, gap, offset = TRIALS[cid - 1340]
    store = base + 64 + offset
    return store, store + 4*(gap + 1)
