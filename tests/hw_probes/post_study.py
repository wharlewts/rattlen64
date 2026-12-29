"""Score the two resident panels under the preregistered rules.

Before any next_sled hardware run, save the discovery-only prediction.

    python3 -B post_study.py campaign.json --freeze >predictions.json

After validation, use the combined campaign and the same discovery block.

    python3 -B post_study.py campaign.json --frozen predictions.json

Use --discovery LABEL if the inventory contains several next_post blocks.
"""
import argparse
import csv
import json
from pathlib import Path
import sys

import post
import sled

GROUPS = {"next_post": post, "next_sled": sled}
FIXED = {"mi": 12, "sp": 20}


def family(index):
    return "mi" if index < 2 else "sp"


def validate(profile, words):
    if words.keys() != profile.EXPECTED.keys() or any(
            type(v) is not int or not 0 <= v < 2**32 for v in words.values()):
        raise ValueError("incomplete or invalid panel")
    key = profile.GROUP[0], 0
    if words[key] != profile.EXPECTED[key]:
        raise ValueError("failed panel preflight")


def threshold(samples, name):
    """Require unanimity within and across directions, gaps and repeats."""
    def fallback(reason):
        return dict(calibrated=False, gap=FIXED[name], reason=reason)

    seen = []
    for n, gap in enumerate(post.GAPS):
        levels = set()
        for index in range(4):
            if family(index) != name:
                continue
            key = 1800 + n, index
            for sample in samples:
                diff = sample[key] ^ post.EXPECTED[key]
                if diff & ~0x400:
                    return fallback(f"control mismatch at gap {gap}")
                levels.add(diff == 0)
        if len(levels) != 1:
            return fallback(f"direction or repeat disagreement at gap {gap}")
        seen.append(levels.pop())
    if seen[0] or not seen[-1] or seen != sorted(seen):
        return fallback("no single bracketed transition")
    start = seen.index(True)
    lo, hi = post.GAPS[start - 1] + 1, post.GAPS[start]
    return dict(calibrated=True, gap=hi, interval=[lo, hi])


def calibrate(samples):
    if len(samples) != 6:
        raise ValueError("expected six discovery runs")
    for words in samples:
        validate(post, words)
    return {name: threshold(samples, name) for name in FIXED}


def levels(profile, thresholds):
    for n, gap in enumerate(profile.GAPS):
        cid = profile.GROUP[1] + n
        for index in range(4):
            name = family(index)
            word = profile.EXPECTED[cid, index]
            yield dict(case=cid, index=index, gap=gap, family=name,
                       held=profile is sled and gap in sled.HELD,
                       h0=word, h1=word ^ (0x400 if gap < 12 else 0),
                       fixed=word ^ (0x400 if gap < FIXED[name] else 0),
                       conditional=word ^ (0x400 if gap < thresholds[name]["gap"] else 0))


def rows(group, words, thresholds):
    profile = GROUPS[group]
    validate(profile, words)
    for row in levels(profile, thresholds):
        key = row["case"], row["index"]
        store, sample = profile.pcs(*key)
        hardware = words[key]
        diff = hardware ^ row["h0"]
        context = bool(diff & ~0x400)
        # An SP context mismatch also fails the range control.
        outside = row["family"] == "sp" and (
            context or (row["gap"] < 17 and not diff) or (row["gap"] >= 24 and bool(diff)))
        yield dict(**row, store=hex(store), sample=hex(sample), hardware=hardware,
                   context_error=context, sp_range_error=outside)


def score(data):
    errors = {f"{name}_errors": sum(row[name] != row["hardware"] for row in data)
              for name in ("h0", "h1", "fixed", "conditional")}
    return dict(trials=len(data), **errors,
                context_errors=sum(row["context_error"] for row in data),
                sp_range_errors=sum(row["sp_range_error"] for row in data))


def read_block(campaign, block):
    from campaign import restore
    runs = block["runs"]
    if (len(runs) != 6 or sum(r["silent"] is True for r in runs) != 3
            or sum(r["silent"] is False for r in runs) != 3):
        raise ValueError("require three normal and three silent captures")
    return [restore(block["group"], r["digest"], campaign["outputs"][r["digest"]]) for r in runs]


def freeze(campaign, label=None):
    if (campaign["domain"], campaign["reset"], campaign["memory_bytes"]) != ("I_boot", "warm", 8 << 20):
        raise ValueError("wrong campaign scope")
    blocks = campaign["blocks"]
    candidates = [k for k in blocks if blocks[k]["group"] == "next_post" and label in (None, k)]
    if len(candidates) != 1:
        raise ValueError("select one next_post discovery block")
    block = blocks[candidates[0]]
    thresholds = calibrate(read_block(campaign, block))
    holdout = [[r["case"], r["index"], r["gap"], r["conditional"]]
               for r in levels(sled, thresholds) if r["held"]]
    return dict(discovery=candidates[0], source=block["capture_commit"], diff=block["capture_diff"],
                rom_sha256=block["rom_sha256"], digests=[r["digest"] for r in block["runs"]],
                thresholds=thresholds, columns=["case", "index", "gap", "conditional"], holdout=holdout)


def report(campaign, frozen, full=False):
    for label, block in campaign["blocks"].items():
        group = block["group"]
        if group not in GROUPS:
            continue
        samples = read_block(campaign, block)
        for i, words in enumerate(samples):
            run = block["runs"][i]
            meta = dict(block=label, group=group, run=i + 1, silent=run["silent"], digest=run["digest"])
            data = list(rows(group, words, frozen["thresholds"]))
            if full:
                for row in data:
                    yield meta | row
            elif group == "next_post":
                yield meta | dict(panel="discovery" if label == frozen["discovery"] else "repeat") | score(data)
            else:
                for held in (False, True):
                    selected = [r for r in data if r["held"] == held]
                    yield meta | dict(panel="held" if held else "shared") | score(selected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("campaign", type=Path)
    parser.add_argument("--discovery")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--freeze", action="store_true")
    mode.add_argument("--frozen", type=Path)
    parser.add_argument("--csv", action="store_true")
    opts = parser.parse_args()
    data = json.loads(opts.campaign.read_text())
    prediction = freeze(data, opts.discovery)
    if opts.freeze:
        if any(b["group"] == "next_sled" for b in data["blocks"].values()):
            parser.error("use a discovery-only campaign to freeze predictions")
        print(json.dumps(prediction, indent=2))
    else:
        if prediction != json.loads(opts.frozen.read_text()):
            parser.error("discovery block or prediction changed")
        records = list(report(data, prediction, opts.csv))
        if opts.csv:
            writer = csv.DictWriter(sys.stdout, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)
        else:
            print(json.dumps(records, indent=2))
