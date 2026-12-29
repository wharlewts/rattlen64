"""Freeze one global phase on h1 and h2, then score four h3 panels offline."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path

from audit_pair import digest, require
from campaign import apply_changes, model, restore
from run import LIMIT
import sled

TRAIN = Path(__file__).resolve().parents[2] / "tools/timing_candidate"
HASHES = {
    "rp-first.json": "954eeaa17bba3a11154c8183d2499f199105c68bdcde2e542a78e9279293a085",
    "cp-first.json": "026271eb753568a2d9f2fc377a6c5b573f6e80ecc62c215294ca918b40f32b95",
}
PANELS = {"phase": 61, "cross": 121, "post": 121, "sled": 121}
PHASES = (0, 3, 6)
RESERVED = {(1840 + sled.GAPS.index(gap), action)
            for gap in (17, 19, 21, 23, 25, 27) for action in range(4)}


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def read(path, expected=None):
    raw = path.read_bytes()
    if expected:
        require(digest(raw) == expected, f"changed training input {path.name}")
    return json.loads(raw, object_pairs_hook=unique)


def choose(totals):
    require(len(totals) == len(PHASES), "expected three phase totals")
    return PHASES[min(range(3), key=totals.__getitem__)]


def block(report, label):
    rows = [row for row in report["runs"] if row["block"] == label]
    require(len(rows) == 6, f"expected six resets for {label}")
    return rows


def training():
    repaired, comparison = [read(TRAIN / name, sha) for name, sha in HASHES.items()]
    runners = repaired["runners"]
    require(len(set(runners)) == len(runners) == 3, "expected three distinct runners")
    totals = [0, 0, 0]
    images = {}
    for panel in PANELS:
        for visit in ("h1", "h2"):
            label = f"{visit}:{panel}"
            rows = block(repaired, label)
            counts = Counter(row["image"] for row in rows)
            require(sorted(counts.values()) == [3, 3] and images.setdefault(panel, counts) == counts,
                    "inconsistent training images")
            # Comparison runner outcomes do not participate in selection.
            for row, other in zip(rows, block(comparison, label), strict=True):
                require(all(row[k] == other[k] for k in ("image", "digest", "immediate")),
                        "training observations disagree")
                for i, errors in enumerate(row["errors"]):
                    totals[i] += errors
    phase = choose(totals)
    require(totals == [232, 254, 290] and phase == 0, "preregistered training totals changed")
    return dict(phases=PHASES, totals=totals, phase=phase, runners=runners,
                images=images, words=12*sum(PANELS.values()), hashes=HASHES)


def predicted(replay, group, key):
    changes = replay["predictions"][key]
    require(digest(json.dumps(changes, separators=(",", ":")).encode()) == key,
            "invalid prediction digest")
    words = model(group)
    apply_changes(words, changes)
    return words


def score_one(replay, campaign, group, row, sample, image, index):
    require(row["image"] == image and row["digest"] == sample["digest"], "unpaired reset")
    steps = row["steps"]
    require(len(steps) == 3 and all(type(s) is int and 0 < s <= LIMIT for s in steps),
            "invalid step count")
    hw = campaign["outputs"][row["digest"]]
    require(row["immediate"] == sample["unresolved"] == len(hw), "wrong measurement delta count")
    actual = restore(group, row["digest"], hw)
    require(len(row["predictions"]) == 3, "missing prediction")
    expected = predicted(replay, group, row["predictions"][index])
    missed = {k for k, v in actual.items() if v != expected[k]}
    require(len(row["errors"]) == 3 and type(row["errors"][index]) is int
            and len(missed) == row["errors"][index], "wrong fixed-phase error count")
    result = dict(silent=sample["silent"], image=image, digest=row["digest"], steps=steps[index],
                  prediction=row["predictions"][index], errors=len(missed), words=len(actual))
    if group == "next_sled":
        require(RESERVED <= actual.keys() and len(RESERVED) == 24, "incomplete reserved sled")
        result.update(reserved_errors=len(missed & RESERVED), reserved_words=len(RESERVED))
    return result


def panel_score(replay, campaign, name, frozen):
    label = "h3:" + name
    record = campaign["blocks"][label]
    group = "next_" + name
    require(record["group"] == group, "wrong panel")
    images = record["rom_sha256"]
    require(len(images) == 2 and set(images) == set(frozen["images"][name]), "changed ROMs")
    samples = record["runs"]
    require(all(type(s["silent"]) is bool for s in samples)
            and Counter(s["silent"] for s in samples) == {False: 3, True: 3}, "wrong observer mix")
    index = PHASES.index(frozen["phase"])
    resets = []
    for i, (row, sample) in enumerate(zip(block(replay, label), samples, strict=True), 1):
        image = images[int(sample["silent"])]
        one = score_one(replay, campaign, group, row, sample, image, index)
        require(one["words"] == PANELS[name], "changed panel size")
        resets.append(dict(reset_index=i, **one))
    panel = dict(resets=resets, errors=sum(r["errors"] for r in resets), words=6*PANELS[name])
    if name == "sled":
        panel.update(reserved_errors=sum(r["reserved_errors"] for r in resets), reserved_words=144)
    return panel


def score(replay, campaign, frozen):
    require(replay["runners"] == frozen["runners"], "wrong phase order or runner digest")
    require(campaign["domain"] == "I_boot" and campaign["reset"] == "warm"
            and campaign["memory_bytes"] == 8 << 20, "expected 8 MiB warm campaign")
    require(campaign["unique_nonces"] == sum(len(b["runs"]) for b in campaign["blocks"].values()),
            "wrong nonce count")
    panels = {name: panel_score(replay, campaign, name, frozen) for name in PANELS}
    errors = sum(panel["errors"] for panel in panels.values())
    return dict(training=frozen, visit="h3", phase=frozen["phase"], panels=panels,
                resets=24, words=6*sum(PANELS.values()), errors=errors, unresolved=errors)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("replay", type=Path, nargs="?")
    parser.add_argument("campaign", type=Path, nargs="?")
    args = parser.parse_args()
    if bool(args.replay) != bool(args.campaign):
        parser.error("provide both replay and campaign, or neither for training only")
    frozen = training()
    result = score(read(args.replay), read(args.campaign), frozen) if args.replay else frozen
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
