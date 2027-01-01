"""Active VI bank measurements. Raw timing fields never enter the fixed pass total."""
from hashlib import sha256
from typing import NamedTuple


COUNTS = [8] + [7] * 16 + [4]


class Study(NamedTuple):
    group: str
    base: int
    phase: int
    offset: int

    @property
    def layout(self):
        return self.base, self.base + 1, COUNTS

    @property
    def keys(self):
        return [(case, i) for case, n in enumerate(COUNTS, self.base) for i in range(n)]


EARLY = Study("next_vibank", 2300, 80, 0)
MID = Study("next_vimid", 2320, 256, 0x10000)
GROUP, KEYS = EARLY.group, EARLY.keys
HEADER = [0x56494231, 0x20e, 0x00100000, 320, 0, 0, 525, 0xc15]
# (CPU bank, framebuffer bank, clean conflict). The other prime is hot.
FORWARD = [(a, b, miss) for a, b in ((2, 2), (2, 3), (3, 3), (3, 2)) for miss in (False, True)]
ORDER = FORWARD + FORWARD[::-1]
BAND = 1024


def digest(words):
    return sha256(b"".join(w.to_bytes(4, "big") for w in words)).hexdigest()


def decode_words(words, mode, study=EARLY):
    """Keep every observation, even when a precondition failed."""
    if mode not in ("default", "pipeline", "hardware") or len(words) != len(study.keys):
        raise ValueError("unexpected mode or record count")
    failures = []
    if words[:8] != HEADER:
        failures.append(f"{study.base} entry, buffer or completion marker")
    if any(words[-4:-1]) or (words[-1] & ~0x20):
        failures.append(f"{study.base+17} restoration or DP busy")
    visits = [words[i:i+7] for i in range(8, 120, 7)]
    for case, ((_, screen, miss), row) in enumerate(zip(ORDER, visits, strict=True), study.base + 1):
        origin, start, end, total, tally, marker, data = row
        if origin != (screen << 20) + study.offset or start != study.phase or not start < end <= 510 or end & 1:
            failures.append(f"{case} origin or phase")
        if data or tally > 2048:
            failures.append(f"{case} data or phase tally")
        if mode == "default":
            if (total, tally, marker) != (32768, 2048, 3):
                failures.append(f"{case} default Count control")
        else:
            valid = 32768 <= total - 18432 <= 393216 if miss else total == 18432
            if marker or not valid:
                failures.append(f"{case} Count marker or interval")
    return dict(digest=digest(words), header=words[:8], visits=visits, restore=words[-4:],
                failures=failures, unresolved_controls=len(failures))


def contrast(samples, study=EARLY):
    """Same bank minus other bank. No outlier exclusion or observer pooling."""
    if not samples:
        raise ValueError("empty VI sample set")
    failures = sum(s["unresolved_controls"] for s in samples)
    result = []
    for offset, direction in ((0, "forward"), (8, "reverse")):
        for cpu in (2, 3):
            columns = [ORDER.index((cpu, screen, True), offset, offset + 8)
                       for screen in (cpu, 5 - cpu)]
            same, other = [[s["visits"][i][3] for s in samples] for i in columns]
            low, high = min(same) - max(other), max(same) - min(other)
            if failures:
                verdict = "invalid controls"
            elif low > BAND:
                verdict = "same slower"
            elif high < -BAND:
                verdict = "other slower"
            elif -BAND <= low and high <= BAND:
                verdict = "inside band"
            else:
                verdict = "unresolved"
            result.append(dict(cpu_bank=cpu, order=direction, cases=[study.base+1+i for i in columns],
                               paired=[a-b for a, b in zip(same, other)], bounds=[low, high],
                               verdict=verdict))
    return result
