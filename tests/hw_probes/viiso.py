"""Within-run equal-span contrasts. Case numbering and threshold fixed per study."""
from viwidth import Study, decode_words


class Matched(Study):
    """Reuse the geometry decoder with a packed X increment and H end."""

    @property
    def group(self):
        return "next_viiso" + self.name


SPAN160 = Matched("160", 2720, 0x56494931, (0x100 << 10) | 0x2ec, (0x200 << 10) | 0x1ac)
SPAN240 = Matched("240", 2740, 0x56494932, (0x180 << 10) | 0x2ec, (0x200 << 10) | 0x24c)
STUDIES = {study.name: study for study in (SPAN160, SPAN240)}
BAND = 256
CELLS = {2: [3, 6, 4, 5], 3: [14, 11, 13, 12]}


def evaluate(terms, valid):
    low, high = sum(map(min, terms)), sum(map(max, terms))
    if not valid:
        verdict = "invalid controls"
    elif low > BAND:
        verdict = "positive"
    elif high < -BAND:
        verdict = "negative"
    elif low >= -BAND and high <= BAND:
        verdict = "inside band"
    else:
        verdict = "unresolved"
    return dict(paired=list(map(sum, zip(*terms, strict=True))), bounds=[low, high], verdict=verdict)


def contrast(study, samples):
    if not samples:
        raise ValueError("empty VI equal-span sample")
    valid = all(not row["failures"] for row in samples)
    result = []
    for cpu, offsets in CELLS.items():
        sa, oa, sb, ob = [[row["visits"][i-1][3] for row in samples] for i in offsets]
        neg_oa, neg_sb, neg_ob = ([-v for v in vals] for vals in (oa, sb, ob))
        result.append(dict(cpu_bank=cpu, cases=[study.base+i for i in offsets],
                           wide=evaluate([sa, neg_oa], valid),
                           narrow=evaluate([sb, neg_ob], valid),
                           interaction=evaluate([sa, neg_oa, neg_sb, ob], valid),
                           same_wide_minus_narrow=evaluate([sa, neg_sb], valid),
                           other_wide_minus_narrow=evaluate([oa, neg_ob], valid)))
    return result


def summarize(study, samples):
    if len(samples) != 6:
        raise ValueError("need three normal and three silent runs")
    raw = [s["header"] + sum(s["visits"], []) + s["restore"] for s in samples]
    for row, words in zip(samples, raw, strict=True):
        if row != decode_words(study, words, "hardware"):
            raise ValueError("mismatched equal-span sample")
    varying = [dict(id=case, index=i, values=list(v)) for (case, i), v in
               zip(study.keys, zip(*raw, strict=True), strict=True) if len(set(v)) > 1]
    normal, silent = contrast(study, samples[:3]), contrast(study, samples[3:])
    verdicts = [row["interaction"]["verdict"] for row in normal + silent]
    if "invalid controls" in verdicts:
        outcome = "invalid controls"
    elif all(v == "positive" for v in verdicts):
        outcome = "prediction supported"
    elif any(v in ("negative", "inside band") for v in verdicts):
        outcome = "prediction contradicted"
    else:
        outcome = "unresolved"
    return dict(samples=samples, varying=varying, normal=normal, silent=silent, outcome=outcome)
