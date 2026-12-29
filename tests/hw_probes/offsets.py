"""I-cache offsets and distance hypotheses. Timing UNPINNED.

See docs/validation/ip2-offset-predictions.md for the frozen tables.
Each sample records pending SP, all six mask bits and IP2 before, early
and late, using gap.py's packing. The four rows within a case differ
only in which of the two subsequent instruction lines are invalidated.
"""
MATRIX = (
    (0, (5, 6, 7, 11, 12)),
    (4, (4, 5, 6, 11, 12)),
    (12, (2, 3, 4, 10, 11)),
    (20, (0, 1, 2, 8, 9)),
    (24, (0, 1, 2, 7, 8)),
)
TRIALS = tuple((offset, gap) for offset, gaps in MATRIX for gap in gaps)
GROUP = (1455, 1430, [1] + [4] * len(TRIALS))
EXPECTED = {(1455, 0): 0x4F465331}
EXPECTED.update({(cid, i): 0x201 for cid in range(1430, 1455) for i in range(4)})
INVALIDATE = ((), (1,), (2,), (1, 2))


def pcs(cid, index):
    if not 1430 <= cid <= 1454 or not 0 <= index < 4:
        raise ValueError("unknown offset trial")
    offset, gap = TRIALS[cid - 1430]
    store = 0x80001100 + (cid - 1430) * 320 + 64 + offset
    return store, store + (gap + 1) * 4


def predict_word(cid, index, cutoff=4):
    if cutoff not in (2, 3, 4):
        raise ValueError("unregistered cutoff")
    store, sample = pcs(cid, index)
    gap = (sample - store) // 4 - 1
    distances = (8 * line - (store % 32) // 4 for line in INVALIDATE[index])
    clear = gap >= 12 or any(cutoff <= d <= gap + 2 for d in distances)
    return 0x201 if clear else 0x601


def rows(words):
    if words.keys() != EXPECTED.keys() or any(
            type(v) is not int or not 0 <= v < 2**32 for v in words.values()):
        raise ValueError("incomplete or invalid offset run")
    if words[1455, 0] != EXPECTED[1455, 0]:
        raise ValueError("failed offset preflight")
    for cid in range(1430, 1455):
        for index in range(4):
            store, sample = pcs(cid, index)
            hardware = words[cid, index]
            yield dict(case=cid, index=index, store=hex(store), sample=hex(sample),
                       gap=(sample - store) // 4 - 1, h0=EXPECTED[cid, index],
                       h1=predict_word(cid, index), l3=predict_word(cid, index, 3),
                       l2=predict_word(cid, index, 2), hardware=hardware,
                       context_error=bool((hardware ^ 0x201) & ~0x400))


def score(words):
    data = list(rows(words))
    counts = {f"{rule}_errors": sum(d[rule] != d["hardware"] for d in data)
              for rule in ("h0", "h1", "l3", "l2")}
    return dict(trials=len(data), **counts, context_errors=sum(d["context_error"] for d in data))
