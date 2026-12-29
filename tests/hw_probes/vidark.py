"""VI mode and origin interaction. These are measurement records only."""
from vibank import BAND, HEADER as EARLY_HEADER, Study, digest


DARK = Study("next_vidark", 2520, 80, 0)
HEADER = [0x56444b31, *EARLY_HEADER[1:]]
# CPU bank, origin bank, clean miss, blank. Reverse relative order at CPU 3.
FIRST = [(2, 2, False, False), (2, 2, False, True),
         (2, 2, True, False), (2, 2, True, True),
         (2, 3, True, True), (2, 3, True, False),
         (2, 3, False, True), (2, 3, False, False)]
ORDER = FIRST + [(3, 5-screen, miss, blank) for _, screen, miss, blank in reversed(FIRST)]


def decode_words(words, mode, study=DARK):
    if study != DARK or mode not in ("hardware", "pipeline", "default") or len(words) != len(DARK.keys):
        raise ValueError("wrong VI mode, profile or packet size")
    failures = []
    if words[:8] != HEADER:
        failures.append("2520 entry, buffer or completion marker")
    if any(words[-4:]):
        failures.append("2537 restoration or DP busy")
    visits = [words[i:i+7] for i in range(8, 120, 7)]
    for case, ((_, screen, miss, blank), row) in enumerate(zip(ORDER, visits, strict=True), 2521):
        origin, first, last, total, tally, marker, data = row
        ctrl = 0x20c if blank else 0x20e
        end = last & 1023
        if origin != screen << 20 or (first & 1023) != 80 or not 80 < end <= 510 or end & 1:
            failures.append(f"{case} origin or phase")
        if first >> 10 != ctrl or last >> 10 != (0x20e << 10) | ctrl:
            failures.append(f"{case} pre, post or restored mode")
        if tally > 2048 or data:
            failures.append(f"{case} tally or data")
        if mode == "default":
            if (total, tally, marker) != (32768, 2048, 3):
                failures.append(f"{case} default Count control")
        else:
            valid = 32768 <= total - 18432 <= 393216 if miss else total == 18432
            if not valid or marker:
                failures.append(f"{case} Count marker or interval")
    return dict(digest=digest(words), header=words[:8], visits=visits, restore=words[-4:],
                failures=failures, unresolved_controls=len(failures))


def bounds(columns, failed):
    paired = list(map(sum, zip(*columns, strict=True)))
    low, high = sum(map(min, columns)), sum(map(max, columns))
    if failed:
        verdict = "invalid controls"
    elif low > BAND:
        verdict = "positive"
    elif high < -BAND:
        verdict = "negative"
    elif -BAND <= low and high <= BAND:
        verdict = "inside band"
    else:
        verdict = "unresolved"
    return dict(paired=paired, bounds=[low, high], verdict=verdict)


def contrast(samples, study=DARK):
    if not samples or study != DARK:
        raise ValueError("missing VI mode samples or wrong study")
    failed = any(s["failures"] for s in samples)
    result = []
    # Columns are same active, other active, same blank, other blank.
    for cpu in (2, 3):
        indices = [ORDER.index((cpu, screen, True, blank))
                   for blank in (False, True) for screen in (cpu, 5 - cpu)]
        cells = [[s["visits"][i][3] for s in samples] for i in indices]
        tests = {"active": (1,-1,0,0), "blank": (0,0,1,-1), "interaction": (1,-1,-1,1),
                 "same_active_minus_blank": (1,0,-1,0), "other_active_minus_blank": (0,1,0,-1)}
        row = dict(cpu_bank=cpu, cases=[2521+i for i in indices])
        for key, signs in tests.items():
            signed = [[sign*v for v in cell] for cell, sign in zip(cells, signs, strict=True) if sign]
            row[key] = bounds(signed, failed)
        result.append(row)
    return result
