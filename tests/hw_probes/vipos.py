"""Signed bank and position effects for constant-width active VI windows."""
from viiso import BAND, contrast as iso_contrast
from viwidth import Study, decode_words


class Position(Study):
    @property
    def group(self):
        return "next_vipos" + self.name


# Reuse the width-study geometry fields. The full slot is left and reduced is right.
SPAN160 = Position("160", 2900, 0x56495031, 0x006c01ac, 0x01ac02ec)
SPAN240 = Position("240", 2920, 0x56495032, 0x006c024c, 0x010c02ec)
STUDIES = {s.name: s for s in (SPAN160, SPAN240)}
LABELS = {"wide": "left", "narrow": "right", "interaction": "interaction",
          "same_wide_minus_narrow": "same_left_minus_right",
          "other_wide_minus_narrow": "other_left_minus_right"}


def contrast(study, samples):
    """Preserve all signed magnitudes, including effects smaller than BAND."""
    result = []
    for bank in iso_contrast(study, samples):
        item = dict(cpu_bank=bank["cpu_bank"], cases=bank["cases"])
        for old, label in LABELS.items():
            metric = bank[old]
            lo, hi = metric["bounds"]
            valid = metric["verdict"] != "invalid controls"
            item[label] = dict(**metric, excludes_zero=(lo > 0 or hi < 0) if valid else None)
        result.append(item)
    return result


def summarize(study, profiles):
    """Gate the prediction independently for each span and observer triplet."""
    decisions, invalid, incomplete = [], False, False
    for name in (study.group, study.group+"-silent"):
        panel = profiles["pipeline"][name]
        rows = panel["samples"]
        if not 1 <= len(rows) <= 3:
            raise ValueError("invalid replicate count")
        incomplete |= len(rows) < 3
        for row in rows:
            words = row["header"] + sum(row["visits"], []) + row["restore"]
            expected = decode_words(study, words, "pipeline")
            if {k: v for k, v in row.items() if k != "steps"} != expected:
                raise ValueError("stale position sample")
            invalid |= bool(row["failures"])
        scores = contrast(study, rows)
        if scores != panel["contrasts"]:
            raise ValueError("stale position score")
        decisions.extend(b["interaction"]["verdict"] for b in scores)
    if invalid:
        return "invalid controls"
    if incomplete:
        return "diagnostic only"
    if all(v == "inside band" for v in decisions):
        return "prediction supported"
    if any(v in ("positive", "negative") for v in decisions):
        return "prediction contradicted"
    return "unresolved"
