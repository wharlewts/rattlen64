"""IP2 mask visibility for NOP gaps 4..16, elapsed timing UNPINNED.

The three calls per placement share the store and sample PCs. Invalidate
the trial before the first and repeat twice without intervening cache ops.
IDs 1308, 1310 and 1312 retain next_gap's NOP trial addresses as controls.
The packed bits match gap.py. Bit 10 records early Cause.IP2.
"""
GAPS = (5, 6, 7, 9, 10, 11, 12, 13, 4, 14, 8, 15, 16)
GROUP = (1313, 1300, [1] + [6]*len(GAPS))
EXPECTED = {(1313, 0): 0x46494E31}
EXPECTED.update({(cid, index): 0x201 for cid in range(1300, 1313) for index in range(6)})


def pcs(cid, index):
    if not 1300 <= cid <= 1312 or not 0 <= index < 6:
        raise ValueError("unknown fine trial")
    trial = (cid - 1300) * 2 + index // 3
    store = 0x80001100 + trial * 320 + (92 if index >= 3 else 72)
    return store, store + 4 * (1 + GAPS[cid - 1300])
