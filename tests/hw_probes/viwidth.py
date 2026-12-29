"""Predeclared active VI geometry experiments, separate from fixed regressions."""
from itertools import product
from typing import NamedTuple

from vibank import digest


class Study(NamedTuple):
    name: str
    base: int
    magic: int
    full: int
    reduced: int

    @property
    def group(self):
        return "next_vi" + self.name

    @property
    def keys(self):
        counts = [10] + [7]*16 + [6]
        return [(cid, i) for cid, n in enumerate(counts, self.base) for i in range(n)]

    @property
    def header(self):
        return [self.magic, 0x20e, 0x100000, 320, 0, 0, 525, 0xc15, 0x006c02ec, 0x200]


WIDTH = Study("width", 2580, 0x56495731, 0x006c02ec, 0x006c01ac)
SCALE = Study("scale", 2600, 0x56495331, 0x200, 0x100)
STUDIES = {s.name: s for s in (WIDTH, SCALE)}
# CPU, origin, conflict, reduced span. Mirror the cell order at CPU 3.
FIRST = [(2, 2, False, False), (2, 2, False, True),
         (2, 2, True, False), (2, 2, True, True),
         (2, 3, True, True), (2, 3, True, False),
         (2, 3, False, True), (2, 3, False, False)]
ORDER = FIRST + [(3, 5-screen, miss, half) for _, screen, miss, half in reversed(FIRST)]


def decode_words(study, words, mode):
    if mode not in ("hardware", "pipeline", "default") or len(words) != 128:
        raise ValueError("wrong VI study mode or packet size")
    if any(type(w) is not int or not 0 <= w <= 0xffffffff for w in words):
        raise ValueError("invalid VI word")
    failures = []
    if words[:10] != study.header:
        failures.append(f"{study.base} entry, buffer or completion")
    if any(words[-6:]):
        failures.append(f"{study.base+17} restoration or DP busy")
    visits = [words[i:i+7] for i in range(10, 122, 7)]
    for idx, ((cpu, screen, miss, half), row) in enumerate(zip(ORDER, visits, strict=True)):
        case = study.base + 1 + idx
        origin, phases, register, total, tally, marker, data = row
        if origin != screen << 20 or register != (study.reduced if half else study.full):
            failures.append(f"{case} origin or geometry")
        end = (phases >> 10) & 1023
        if phases & 1023 != 80 or phases >> 20 != 0x20e or end & 1 or not 82 <= end <= 510:
            failures.append(f"{case} mode or phase")
        if data or tally > 2048:
            failures.append(f"{case} data, readback or tally")
        if mode == "default":
            if (total, tally, marker) != (32768, 2048, 3):
                failures.append(f"{case} default Count control")
        elif miss:
            hot = ORDER.index((cpu, screen, False, half))
            if end <= ((visits[hot][1] >> 10) & 1023):
                failures.append(f"{case} conflict bracket")
            if marker or not 32768 <= total - 18432 <= 393216:
                failures.append(f"{case} conflict interval")
        elif (total, tally, marker) != (18432, 1024, 0):
            failures.append(f"{case} hot interval")
    return dict(digest=digest(words), header=words[:10], visits=visits, restore=words[-6:],
                failures=failures, unresolved_controls=len(failures))


def differences(sf, of, sr, other):
    return dict(full=sf-of, reduced=sr-other, interaction=(sf-of)-(sr-other),
                same_full_minus_reduced=sf-sr, other_full_minus_reduced=of-other)


def contrast(study, samples):
    if not samples:
        raise ValueError("empty geometry sample")
    result = []
    for cpu in (2, 3):
        indices = [ORDER.index((cpu, screen, True, half))
                   for half in (False, True) for screen in (cpu, 5-cpu)]
        cells = [[s["visits"][i][3] for s in samples] for i in indices]
        paired = [differences(*v) for v in zip(*cells, strict=True)]
        all_passes = [differences(*v) for v in product(*cells)]
        row = dict(cpu_bank=cpu, cases=[study.base+1+i for i in indices])
        for key in paired[0]:
            vals = [p[key] for p in all_passes]
            low, high = min(vals), max(vals)
            if any(s["failures"] for s in samples):
                verdict = "invalid controls"
            elif low > 1024:
                verdict = "positive"
            elif high < -1024:
                verdict = "negative"
            elif -1024 <= low and high <= 1024:
                verdict = "inside band"
            else:
                verdict = "unresolved"
            row[key] = dict(paired=[p[key] for p in paired], bounds=[low, high], verdict=verdict)
        result.append(row)
    return result


def summarize(study, samples):
    if len(samples) != 6:
        raise ValueError("need three normal and three silent runs")
    raw = [s["header"] + sum(s["visits"], []) + s["restore"] for s in samples]
    varying = [dict(id=case, index=i, values=list(v)) for (case, i), v in
               zip(study.keys, zip(*raw, strict=True), strict=True) if len(set(v)) > 1]
    normal, silent = contrast(study, samples[:3]), contrast(study, samples[3:])
    if any(s["failures"] for s in samples):
        outcome = "invalid controls"
    elif all(row["full"]["verdict"] == row["interaction"]["verdict"] == "positive"
             for row in normal + silent):
        outcome = "prediction supported"
    else:
        outcome = "unresolved"
    return dict(samples=samples, varying=varying, normal=normal, silent=silent, outcome=outcome)
