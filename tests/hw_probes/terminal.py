"""First observed CURRENT==END and MI.DP on short sync-only lists.

The synchronous model predictions in EXPECTED are separate from both
predeclared length comparisons in diagnose(). See terminal.md.
"""

COMPLETE = 0x54455231
START, BUSY, IRQ = 0x002E0000, 0x160, 0x20
RECOVERY = (IRQ, 0, 0x002E4108, 0)
GUARDS = (0x1357, 0x2468, 0xE9000000, 0xE9000000, 0x369C)
CASES = (2621, 2622, 2623, 2624)
LENGTHS = dict(zip(CASES, (70, 70, 78, 78)))
SET = (2622, 2623)
GROUP = (2620, 2621, [1] + [31]*4)
SAMPLES = ("immediate", "after64", "after1024", "after1280", "after2048",
           "after3072", "held", "idle")


def trial(cid):
    # The model drains on DPC_END. An active FLUSH latch changes STATUS.
    flag = 4 if cid in SET else 0
    end = START + 8*LENGTHS[cid]
    return ((0, 0) + (flag, end, IRQ)*3 + ((flag << 8) | IRQ, end)*4
            + (IRQ, end, 0) + RECOVERY + GUARDS)


EXPECTED = {(2620, 0): COMPLETE}
EXPECTED.update({(cid, i): word for cid in CASES for i, word in enumerate(trial(cid))})


def _window(cid, row):
    end = START + 8*LENGTHS[cid]
    samples = [row[i:i+3] for i in range(2, 11, 3)]
    samples.extend((row[i] >> 8, row[i+1], row[i] & 255) for i in range(11, 21, 2))
    status, current, irq = zip(*samples)
    flag = 4 if cid in SET else 0
    valid = (not row[1] & ~0x770 and all(not s & ~0x777 for s in status)
             and all(s & 7 == flag for s in status[:-1]) and status[-1] == 0
             and all(START <= c <= end and c % 8 == 0 for c in current)
             and tuple(sorted(current)) == current and current[-1] == end
             and all(v in (0, IRQ) for v in irq) and tuple(sorted(irq)) == irq)
    first_end = next((name for name, c in zip(SAMPLES, current) if c == end), None)
    first_irq = next((name for name, v in zip(SAMPLES, irq) if v == IRQ), None)
    return dict(length=LENGTHS[cid], before=row[1], samples=dict(zip(SAMPLES, samples)),
                valid=valid, busy_bracket=bool(row[1] & BUSY and status[0] & BUSY),
                first_end=first_end, first_irq=first_irq,
                end_without_irq=[name for name, c, v in zip(SAMPLES, current, irq)
                                 if c == end and not v],
                irq_with_short_current=[name for name, c, v in zip(SAMPLES, current, irq)
                                        if c < end and v])


def _pair(clear, active, target, recovered):
    eligible = recovered and all(w["valid"] and w["busy_bracket"] for w in (clear, active))
    result = dict(eligible=eligible, target=target, predicted_crossing=None,
                  delayed=None, coincident=None, same_windows=None)
    if eligible:
        ends = [w["first_end"] for w in (clear, active)]
        irqs = [w["first_irq"] for w in (clear, active)]
        result["predicted_crossing"] = ends == [target]*2
        if None in irqs:
            return result
        result["same_windows"] = ends[0] == ends[1] and irqs[0] == irqs[1]
        result["delayed"] = all(w["end_without_irq"] for w in (clear, active))
        result["coincident"] = ends == irqs
    return result


def diagnose(words):
    """Score all 125 observed u32 values from one validated discovery run."""
    if words.keys() != EXPECTED.keys() or any(
            type(v) is not int or not 0 <= v < 2**32 for v in words.values()):
        raise ValueError("incomplete or invalid terminal records")
    stage = words[2620, 0]
    if stage != COMPLETE:
        return dict(stage=stage, recovered=False, bracketed=False, windows={},
                    short=None, reserved=None)
    rows = {cid: tuple(words[cid, i] for i in range(31)) for cid in CASES}
    windows = {cid: _window(cid, row) for cid, row in rows.items()}
    recovered = all(row[0] == 0 and row[19] in (0, IRQ)
                    and row[20] == START + 8*LENGTHS[cid]
                    and row[21:] == (0,) + RECOVERY + GUARDS for cid, row in rows.items())
    short = _pair(windows[2621], windows[2622], "after1024", recovered)
    reserved = _pair(windows[2624], windows[2623], "after1280", recovered)
    return dict(stage=stage, recovered=recovered, windows=windows,
                bracketed=short["eligible"] and reserved["eligible"], short=short, reserved=reserved)
