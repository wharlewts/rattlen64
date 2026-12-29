"""Conditional Count analysis of a complete, separately audited VI capture set."""
from argparse import ArgumentParser
import json
from pathlib import Path
import re

from vidark import DARK, HEADER, ORDER, bounds, contrast, decode_words


IMAGES = ["d5566171aeaf7a1d78aa6082a787c485018e50e70aa817d17fb3cd47f0015b6c",
          "10b28708aa589f7e980fbaadb1003b1588e764a1867d5300802a504301e4c380"]
BLANK = (2522, 2524, 2525, 2527, 2530, 2532, 2533, 2535)
EXPECTED_FAILURES = [f"{case} origin or phase" for case in BLANK]
CELLS = {2: [2523, 2526, 2524, 2525], 3: [2534, 2531, 2533, 2532]}


def validate(lab):
    """Verify reduction consistency. Transport authentication stays in audit_pair."""
    scope = dict(group=DARK.group, domain="I_boot", reset="warm", memory_bytes=8388608,
                 controllers="none", rom_sha256=IMAGES)
    if any(lab.get(k) != v for k, v in scope.items()):
        raise ValueError("wrong VI scope or images")
    if (not re.fullmatch("[0-9a-f]{40}", lab["capture_commit"])
            or not re.fullmatch("[0-9a-f]{64}", lab["capture_diff"])):
        raise ValueError("missing source identity")
    if len(lab["frames"]) != 6 or any(f not in ("720x240", "720x480") for f in lab["frames"]):
        raise ValueError("missing or unexpected frame dimensions")
    samples = lab["samples"]
    if len(samples) != 6:
        raise ValueError("need three normal followed by three silent observations")
    raw = []
    for row in samples:
        if (len(row["header"]) != 8 or len(row["restore"]) != 4 or len(row["visits"]) != 16
                or any(len(r) != 7 for r in row["visits"])):
            raise ValueError("wrong VI measurement layout")
        words = row["header"] + sum(row["visits"], []) + row["restore"]
        if any(type(w) is not int or not 0 <= w <= 0xffffffff for w in words):
            raise ValueError("invalid VI measurement word")
        if decode_words(words, "hardware") != row:
            raise ValueError("altered strict VI sample")
        raw.append(words)
    varying = [dict(id=case, index=i, values=list(v)) for (case, i), v in
               zip(DARK.keys, zip(*raw, strict=True), strict=True) if len(set(v)) > 1]
    if varying != lab["varying"]:
        raise ValueError("altered drift summary")
    if contrast(samples[:3]) != lab["normal"] or contrast(samples[3:]) != lab["silent"]:
        raise ValueError("altered strict VI verdicts")


def gates(sample):
    """Keep every original failure and require the exact registered exception set."""
    errors = []
    if sample["failures"] != EXPECTED_FAILURES:
        errors.append("unexpected original control failures")
    if sample["header"] != HEADER or any(sample["restore"]):
        errors.append("entry, completion or restoration")
    visits = sample["visits"]
    for idx, ((cpu, screen, miss, blank), row) in enumerate(zip(ORDER, visits, strict=True)):
        case = 2521 + idx
        origin, first, last, total, tally, marker, data = row
        ctrl = 0x20c if blank else 0x20e
        if origin != screen << 20 or first != (ctrl << 10 | 80):
            errors.append(f"{case} origin, start or mode")
        if last >> 10 != (0x20e << 10 | ctrl):
            errors.append(f"{case} post or restored mode")
        end = last & 1023
        if blank:
            if end != 0:
                errors.append(f"{case} nonzero blank end")
            if idx+1 >= len(visits) or visits[idx+1][1] & 1023 != 80:
                errors.append(f"{case} missing next gate")
        else:
            if not 82 <= end <= 510 or end & 1:
                errors.append(f"{case} active end")
            if miss:
                hot = ORDER.index((cpu, screen, False, False))
                if end <= (visits[hot][2] & 1023):
                    errors.append(f"{case} active conflict did not outlast hot")
        if marker or data or tally > 2048:
            errors.append(f"{case} marker, load or tally")
        if miss and not 32768 <= total - 18432 <= 393216:
            errors.append(f"{case} conflict interval")
        if not miss and (total, tally) != (18432, 1024):
            errors.append(f"{case} hot sum or tally")
    return errors


def measure(samples):
    """Use the already gated sums directly, retaining the raw end fields."""
    result = []
    for cpu, cases in CELLS.items():
        sa, oa, sb, ob = [[s["visits"][cid-2521][3] for s in samples] for cid in cases]

        def score(plus, minus):
            return bounds(plus + [[-v for v in column] for column in minus], False)

        result.append(dict(cpu_bank=cpu, cases=cases, active=score([sa], [oa]),
                           blank=score([sb], [ob]), interaction=score([sa, ob], [oa, sb]),
                           same_active_minus_blank=score([sa], [sb]),
                           other_active_minus_blank=score([oa], [ob])))
    return result


def analyze(lab):
    validate(lab)
    samples = lab["samples"]
    failures = [gates(s) for s in samples]
    report = dict(protocol="vidark-zero-v1", digests=[s["digest"] for s in samples],
                  strict_unresolved_controls=[s["unresolved_controls"] for s in samples],
                  failures=failures, eligible=False, outcome="inconclusive", normal=[], silent=[])
    if any(failures):
        return report
    report.update(eligible=True, normal=measure(samples[:3]), silent=measure(samples[3:]))
    scores = report["normal"] + report["silent"]
    agreed = all(s["active"]["verdict"] == s["interaction"]["verdict"] == "positive"
                 and s["blank"]["verdict"] == "inside band" for s in scores)
    report["outcome"] = "conditional prediction supported" if agreed else "unresolved"
    return report


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("audit", type=Path)
    report = analyze(json.loads(parser.parse_args().audit.read_text()))
    print(json.dumps(report, indent=2))
    raise SystemExit(int(not report["eligible"]))
