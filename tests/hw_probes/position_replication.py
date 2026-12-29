"""Score the fixed position thresholds from 868782d on a fresh nonce batch."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from slot_replay import POS, TOOL, geo, position, read, require, vipos

ARCHIVE = TOOL / "slots.json"
FROZEN = "2f8125c9eafed0d09b192c686fe3f9a25f31be70de3322ac365732876c5c3908"
REPEAT = TOOL / "position-repeat.json"


def baseline():
    require(sha256(ARCHIVE.read_bytes()).hexdigest() == FROZEN, "changed training data")
    return read(ARCHIVE)


def build(path):
    data = baseline()
    runners = {k: data["runner_sha256"][k] for k in POS}
    inputs = [read(path/f"{key}-{span}.json") for key in POS for span in vipos.STUDIES]
    for row, study in zip(inputs, list(vipos.STUDIES.values())*len(POS), strict=True):
        require(row["band"] == geo.BAND and row["unresolved_hardware_cells"] == 4
                and row["outcome"] == vipos.summarize(study, row["profiles"]), "stale summary")
    series = geo.reduce_inputs(inputs, data["position_images"], runners, vipos.STUDIES, vipos.contrast)
    return dict(frozen=FROZEN, positions=series)


def classify(timing, span, lo, hi):
    require(timing in "FLM" and len(timing) == 1 and span in ("160", "240") and lo <= hi,
            "invalid interval")
    if span == "160":
        return lo > 640 if timing == "L" else hi < 640
    if timing == "F":
        return None
    return hi < -256 if timing == "M" else lo > -256


def score(report):
    require(report["frozen"] == FROZEN, "changed pre-registration")
    before = position(baseline()["position"])
    actual = position(report["positions"])
    def identity(c):
        return c["name"], c["span"], c["observer"], c["bank"]
    reference = {identity(c): c for c in before}
    outcomes, misses = {}, []
    for c in actual:
        timing, span = c["name"][0], c["span"]
        stats = outcomes.setdefault(timing+span, Counter())
        outcome = classify(timing, span, *c["bounds"])
        stats[{True: "matched", False: "missed", None: "unscored"}[outcome]] += 1
        if c["bounds"] != reference[identity(c)]["bounds"]:
            stats["bounds_changed"] += 1
        if outcome is False:
            misses.append(c)
    return dict(outcomes=outcomes, misses=misses, unresolved_hardware=len(actual))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--build", type=Path)
    args = cli.parse_args()
    report = build(args.build) if args.build else read(REPEAT)
    result = score(report)
    print(json.dumps(report if args.build else result, separators=(",", ":")))
