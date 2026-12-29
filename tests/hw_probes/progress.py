"""Compare DP progress during CLEAR, SET, SET, CLEAR. See progress.md.

Only EXPECTED predicts the synchronous model. diagnose() assesses the
measurements separately and reports no elapsed time or FIFO occupancy.
"""

COMPLETE = 0x50524731
START, END = 0x002E0000, 0x002E4000
BUSY, IRQ = 0x160, 0x20
RECOVERY = (IRQ, 0, 0x002E4108, 0)
GUARDS = (0x1357, 0x2468, 0xE9000000, 0xE9000000, 0x369C)
CASES = (2561, 2562, 2563, 2564)
CLEAR = (2561, 2564)
SET = (2562, 2563)
GROUP = (2560, 2561, [1] + [30]*4)
SAMPLES = ("immediate", "after64", "after1024", "held", "released", "idle")


def trial(active):
    # write_mmio_and_step drains the entire list on an unfrozen DPC_END.
    return ((0, 0) + (4 if active else 0, END, IRQ)*4 + (0, END, IRQ)*2
            + (0,) + RECOVERY + GUARDS)


EXPECTED = {(2560, 0): COMPLETE}
EXPECTED.update({(cid, i): word for cid in CASES
                 for i, word in enumerate(trial(cid in SET))})


def _window(row, active):
    samples = [row[i:i+3] for i in range(2, 20, 3)]
    status, current, irq = zip(*samples)
    latch = 4 if active else 0
    flags = (row[1] & 7 == 0 and all(s & 7 == latch for s in status[:4])
             and status[4] & 7 == 0)
    valid = (flags and not row[1] & ~0x777 and all(not s & ~0x777 for s in status)
             and all(START <= c <= END and c % 8 == 0 for c in current)
             and all(v in (0, IRQ) for v in irq)
             and tuple(sorted(current)) == current and tuple(sorted(irq)) == irq)
    busy = bool(row[1] & BUSY and status[0] & BUSY)
    return dict(before=row[1], samples=dict(zip(SAMPLES, samples)), valid=valid,
                busy_bracket=busy, end_without_irq=tuple(
                    name for name, c, v in zip(SAMPLES, current, irq) if c == END and v == 0),
                progress=bool(current[0] < current[3] and irq[0] == 0),
                moved_after64=current[1] < current[3],
                plateau=bool(current[1] == current[3] < END and irq[3] == 0
                             and current[5] > current[3]))


def diagnose(words):
    """Score one complete discovery block keyed by (case, index).

    A failed recovery invalidates all comparative conclusions. Preserve raw
    records even when no conclusion is possible. Never pool separate boots.
    """
    if words.keys() != EXPECTED.keys() or any(
            type(v) is not int or not 0 <= v < 2**32 for v in words.values()):
        raise ValueError("incomplete or invalid DP progress records")
    stage = words[2560, 0]
    result = dict(stage=stage, recovered=False, controls=False, bracketed=False,
                  windows={}, asynchronous_controls=False, set_only_plateau=False)
    if stage != COMPLETE:
        return result
    rows = {cid: tuple(words[cid, i] for i in range(30)) for cid in CASES}
    windows = {cid: _window(row, cid in SET) for cid, row in rows.items()}
    recovered = all(row[0] == 0 and row[17:19] == (0, END)
                    and row[20:] == (0,) + RECOVERY + GUARDS for row in rows.values())
    controls = recovered and all(windows[cid]["valid"] and rows[cid][11:20] == (0, END, IRQ)*3
                                 for cid in CLEAR)
    bracketed = controls and all(windows[cid]["valid"] and windows[cid]["busy_bracket"]
                                 for cid in SET)
    asynchronous = controls and all(windows[cid]["progress"] for cid in CLEAR)
    plateau = (bracketed and asynchronous and all(windows[cid]["plateau"] for cid in SET)
               and all(windows[cid]["moved_after64"] and windows[cid]["busy_bracket"]
                       for cid in CLEAR))
    result.update(recovered=recovered, controls=controls, bracketed=bracketed,
                  windows=windows, asynchronous_controls=asynchronous, set_only_plateau=plateau)
    return result
