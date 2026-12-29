"""Independent full-word test of the two low SI_DRAM_ADDR bits.

The prior next_sibits discovery examined bits 23:0 only. This predicts
a zero upper byte independently of the observed four-byte alignment.
The masks below compare hypotheses for register readback only. No DMA
is started. See docs/validation/github-si-dp.md for the reference paths.
"""
COMPLETE = 0x53495731
MARKER = 0x00275480
GRAY = tuple(i ^ (i >> 1) for i in range(8))
EDGE = (0x0030fffb, 0x0070ffff, 0x00310001, 0x00710005,
        0x00310006, 0x00710002, 0x0030fffc, 0x0070fff8)
WRITES = {
    2051: (MARKER, *(0x002b32c0 + i for i in GRAY), MARKER),
    2052: (MARKER, *(0x006b32c8 + i for i in reversed(GRAY)), MARKER),
    2053: (MARKER, *EDGE, MARKER),
    2054: (0xff2c3ffc, *(0x002c3ffc | 1 << i for i in range(24, 32)), 0x002c3ffc),
    2055: (0xff6c4000, *(0xff6c4000 ^ 1 << i for i in range(24, 32)), 0x006c4000),
    2056: (MARKER,),
}
GROUP = (2050, 2051, [5] + [22] * 5 + [4])
STATUS = {(2050, 1), (2050, 3), (2056, 2)} | {(cid, 20) for cid in range(2051, 2056)}
RAW = {(cid, index): value for cid, seq in WRITES.items()
       for index, value in enumerate(v for address in seq for v in (address, address))}
TAGGED = {k for k, w in RAW.items() if w >> 24}


def table():
    groups = {2050: (COMPLETE, 0, 0, 0, 0)}
    for cid, seq in WRITES.items():
        pairs = [value & 0x00fffffc for value in seq for _ in range(2)]
        groups[cid] = (*pairs, 0, 0)
    return {(cid, i): value for cid, seq in groups.items() for i, value in enumerate(seq)}


EXPECTED = table()


def predicted(cid, i, word, fixture):
    if fixture not in (None, "pak", "sticky", "both"):
        raise ValueError("unknown SI fixture")
    if fixture in ("sticky", "both") and (cid, i) in STATUS:
        return word | 8
    return word


def diagnose(observed):
    """Score low-bit alignment and high-byte behavior separately."""
    if observed[2050, 0] != COMPLETE:
        raise ValueError("incomplete SI word probe")
    status = [observed[k] for k in sorted(STATUS)]
    controls = (status == [0] * len(status) or status == [8] * len(status)) and all(
        observed[k] == v for k, v in EXPECTED.items() if k not in STATUS and
        (k not in RAW or RAW[k] == MARKER))
    repeat = all(observed[cid, i] == observed[cid, i+1] for cid, i in RAW if i % 2 == 0)
    high = {"%d.%d" % k: observed[k] >> 24 for k in RAW if observed[k] >> 24}
    align = {width: sum((observed[k] & 0xffffff) != (w & 0xffffff & -width)
                        for k, w in RAW.items()) for width in (1, 4, 8)}
    return dict(controls=controls, repeat=repeat, status=status, readbacks=len(RAW),
                low24_differences=align, nonzero_high=high, tagged_reads=len(TAGGED),
                zero_differences=sum(observed[k] >> 24 != 0 for k in TAGGED),
                echo_differences=sum(observed[k] >> 24 != RAW[k] >> 24 for k in TAGGED),
                full_word_differences=sum(observed[k] != EXPECTED[k] for k in RAW))
