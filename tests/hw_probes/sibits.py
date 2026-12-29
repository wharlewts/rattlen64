"""SI_DRAM_ADDR readback with all DMA commands excluded.

Compare the pinned implementations in docs/validation/github-si-dp.md.
For these full-word writes Mupen64Plus keeps the low bits in the register,
as did RattleN64 at 276d82a. ares and MiSTer clear bits 0 through 2.
These predictions are specific to the register. The addresses used by
a DMA engine are a separate question.
"""
COMPLETE = 0x53494231
SENTINEL = 0x0027a9c0
LOW = 0x00275480
HIGH = LOW + (4 << 20)
# Match the first sweep in reverse at the end to check order dependence.
SWEEPS = ((LOW, False), (HIGH, True), (HIGH + 8, False), (LOW + 8, True), (LOW, True))
GROUP = (1950, 1951, [5] + [22] * 5 + [4])
STATUS = {(1950, 1), (1950, 3), (1956, 2)} | {(cid, 20) for cid in range(1951, 1956)}
DATA = {(cid, i) for cid in range(1951, 1956) for i in range(2, 18)}


def address_table(clear):
    """Independent address predictions for the immediate and post-SYNC reads."""
    words = {1950: (COMPLETE, 0, 0, 0, 0)}
    for cid, (base, reverse) in enumerate(SWEEPS, 1951):
        values = sorted(range(8), reverse=reverse)
        pairs = [((base | low) & ~clear) for low in values for _ in range(2)]
        words[cid] = (SENTINEL, SENTINEL, *pairs, SENTINEL, SENTINEL, 0, 0)
    words[1956] = (LOW, LOW, 0, 0)
    return {(cid, i): word for cid, record in words.items() for i, word in enumerate(record)}


MUPEN = address_table(0)
ARES_MISTER = address_table(7)
EXPECTED = address_table(3)


def predicted(cid, i, word, fixture):
    if fixture not in (None, "pak", "sticky", "both"):
        raise ValueError("unknown SI fixture")
    if fixture in ("sticky", "both") and (cid, i) in STATUS:
        return word | 8
    return word


def diagnose(observed):
    """Report both candidate scores, regardless of the model at dispatch."""
    if observed[1950, 0] != COMPLETE:
        raise ValueError("incomplete SI readback")
    status = [observed[key] for key in sorted(STATUS)]
    controls = (status == [0] * len(status) or status == [8] * len(status)) and all(
        observed[key] == MUPEN[key] for key in MUPEN.keys() - DATA - STATUS)
    aligned = all(observed[key] == MUPEN[key] for key in DATA if MUPEN[key] % 8 == 0)
    repeat = all(observed[cid, i] == observed[cid, i + 1] for cid, i in DATA if i % 2 == 0)
    reverse = all(observed[1951, 2 + 2 * j] == observed[1955, 16 - 2 * j] for j in range(8))
    return dict(controls=controls, aligned=aligned, repeat=repeat, reverse=reverse,
                register_words=len(DATA), status=status,
                mupen_differences=sum(observed[key] != MUPEN[key] for key in DATA),
                ares_mister_differences=sum(observed[key] != ARES_MISTER[key] for key in DATA))
