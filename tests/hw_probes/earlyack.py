"""Compare matched MI_MODE writes at END with busy pipe and MI.DP low.

EXPECTED describes the synchronous model. diagnose() evaluates the
predeclared physical windows and matched controls in earlyack.md.
"""

COMPLETE = 0x45414B31
START, BUSY, IRQ = 0x002E0000, 0x160, 0x20
RECOVERY = (IRQ, 0, 0x002E4108, 0)
GUARDS = (0x1357, 0x2468, 0xE9000000, 0xE9000000, 0x369C)
CASES = (2761, 2762, 2763, 2764)
LENGTHS = dict(zip(CASES, (70, 70, 78, 78)))
ACK = (2762, 2763)
GROUP = (2760, 2761, [1] + [31]*4)
SAMPLES = ("immediate", "after64", "after1024", "before_write", "after2048",
           "after3072", "held", "idle")


def trial(cid):
    # In the model the original terminal IRQ is already pending at the store.
    later = 0 if cid in ACK else IRQ
    end = START + 8*LENGTHS[cid]
    return ((0, 0) + (0, end, IRQ)*3 + (IRQ | (later << 25), end) + (later, end)*4
            + (0,) + RECOVERY + GUARDS)


EXPECTED = {(2760, 0): COMPLETE}
EXPECTED.update({(cid, i): word for cid in CASES for i, word in enumerate(trial(cid))})


def _window(cid, row):
    end = START + 8*LENGTHS[cid]
    samples = [row[i:i+3] for i in range(2, 11, 3)]
    samples.append((row[11] >> 8 & 0x7ff, row[12], row[11] & 255))
    samples.extend((row[i] >> 8, row[i+1], row[i] & 255) for i in range(13, 21, 2))
    post_status, post_irq = row[11] >> 19 & 0x7ff, row[11] >> 25 & IRQ
    status, current, irq = zip(*samples)
    valid = (not row[11] >> 31 and not row[1] & ~0x770 and not post_status & ~0x770
             and all(not s & ~0x770 for s in status)
             and all(START <= c <= end and c % 8 == 0 for c in current)
             and tuple(sorted(current)) == current
             and all(v in (0, IRQ) for v in irq)
             and tuple(sorted(irq[:4])) == irq[:4]
             and tuple(sorted((post_irq, *irq[4:]))) == (post_irq, *irq[4:]))
    low_window = bool(valid and row[1] & BUSY and status[0] & BUSY
                      and samples[3] == (0x60, end, 0) and (post_status, post_irq) == (0x60, 0))
    first_later = next((name for name, v in zip(SAMPLES[4:], irq[4:]) if v), None)
    return dict(length=LENGTHS[cid], write=0x800 if cid in ACK else 0, before=row[1],
                samples=dict(zip(SAMPLES, samples)), post_status=post_status, post_irq=post_irq,
                valid=valid, low_window=low_window, first_later=first_later,
                settled=status[-2:] == (0, 0) and current[-2:] == (end, end))


def _pair(control, active, recovered):
    bracketed = recovered and control["low_window"] and active["low_window"]
    eligible = (bracketed and control["settled"] and active["settled"]
                and control["first_later"] is not None)
    result = dict(bracketed=bracketed, eligible=eligible, later_irq=None,
                  same_window=None, suppressed_through_idle=None)
    if eligible:
        result["later_irq"] = active["first_later"] is not None
        result["same_window"] = active["first_later"] == control["first_later"]
        result["suppressed_through_idle"] = active["first_later"] is None
    return result


def diagnose(words):
    """Score 125 observed u32 values from one validated discovery block."""
    if words.keys() != EXPECTED.keys() or any(
            type(v) is not int or not 0 <= v < 2**32 for v in words.values()):
        raise ValueError("incomplete or invalid early ACK records")
    stage = words[2760, 0]
    if stage != COMPLETE:
        return dict(stage=stage, recovered=False, bracketed=False, windows={},
                    short=None, reserved=None)
    rows = {cid: tuple(words[cid, i] for i in range(31)) for cid in CASES}
    windows = {cid: _window(cid, row) for cid, row in rows.items()}
    recovered = all(row[0] == 0 and row[19] in (0, IRQ)
                    and row[20] == START + 8*LENGTHS[cid]
                    and row[21:] == (0,) + RECOVERY + GUARDS for cid, row in rows.items())
    short = _pair(windows[2761], windows[2762], recovered)
    reserved = _pair(windows[2764], windows[2763], recovered)
    return dict(stage=stage, recovered=recovered, windows=windows,
                bracketed=short["bracketed"] and reserved["bracketed"], short=short, reserved=reserved)
