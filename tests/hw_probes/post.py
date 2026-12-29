"""SP source and MI mask writes with resident NOPs.

See docs/validation/ip2-post-predictions.md. The four actions and packed
measurements are the even indices of next_edges actions 0–3.
"""
import edges

GAPS = (*range(17), 18, 20, 22, 24, 26, 28, 29, 30, 31, 32, 36, 48, 64)
ACTIONS = edges.ACTIONS[:4]
# Preserve the exact next_edges code locations on its six common gaps.
STARTS = {gap: 0x80001100 + 320 * n for n, gap in enumerate(edges.GAPS)}
EXTRA = tuple(gap for gap in GAPS if gap not in STARTS)
STARTS.update({gap: 0x80001900 + 448 * n for n, gap in enumerate(EXTRA)})


def matrix(first, magic):
    words = {(first + 30, 0): magic}
    for cid in range(first, first + 30):
        for index, action in enumerate(ACTIONS):
            words[cid, index] = edges.pack(*action)
    return (first + 30, first, [1] + [4] * 30), words


def pcs(cid, index):
    if not 1800 <= cid <= 1829 or not 0 <= index < 4:
        raise ValueError("unknown post trial")
    gap = GAPS[cid - 1800]
    store = STARTS[gap] + 72
    return store, store + 4 * (gap + 1)


GROUP, EXPECTED = matrix(1800, 0x504F5331)
