"""Replay separate warm visits against the original IP2 freeze without fitting."""
import argparse
import csv
import json
from pathlib import Path
import sys

import ip2_predictions as ip
import post_study as post

DATA = Path(__file__).resolve().parents[2] / "docs/validation"
PANELS = ("phase", "cross", "post", "sled")


def load(name):
    return json.loads((DATA / f"architecture-{name}.json").read_text())


def report(data):
    initial = load("initial")
    frozen = load("freeze")
    if post.freeze(initial) != frozen:
        raise ValueError("original predictions changed")
    if (data["domain"], data["reset"], data["memory_bytes"],
            data["controller_inputs"]) != ("I_boot", "warm", 8 << 20, "none"):
        raise ValueError("different initial conditions")
    if len(data["blocks"]) * 6 != data["unique_nonces"]:
        raise ValueError("invalid run count")
    for label, block in data["blocks"].items():
        _, panel = label.split(":")
        if (panel not in PANELS or block["group"] != "next_" + panel or
                block["rom_sha256"] != initial["blocks"][panel]["rom_sha256"]):
            raise ValueError(f"unexpected image at {label}")
        samples = post.read_block(data, block)
        for i, (run, words) in enumerate(zip(block["runs"], samples, strict=True), 1):
            yield summarize(label, i, run, block["group"], words, frozen)


def summarize(label, i, run, group, words, frozen):
    resident = group in post.GROUPS
    rule = "conditional" if resident else "h1"
    rows = list(post.rows(group, words, frozen["thresholds"]) if resident else ip.rows(group, words))
    misses = [r for r in rows if r[rule] != r["hardware"]]
    h0 = sum(r["hardware"] != r["h0"] for r in rows)
    if h0 != run["unresolved"]:
        raise ValueError(f"incorrect immediate-model count at {label}/{i}")
    phase = [hex(words[1345, j]) for j in (6, 7)] if group == "next_phase" else []
    return dict(block=label, run=i, silent=run["silent"], trials=len(rows),
                immediate=h0, context=sum(r["context_error"] for r in rows),
                rule=rule, errors=len(misses), phase_pair=" ".join(phase),
                held_errors=sum(r["held"] for r in misses) if group == "next_sled" else "",
                failed_words=" ".join(f"{r['case']}.{r['index']}@{r['gap']}" for r in misses))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("campaign", type=Path)
    args = parser.parse_args()
    scores = list(report(json.loads(args.campaign.read_text())))
    if not scores:
        parser.error("empty campaign")
    out = csv.DictWriter(sys.stdout, fieldnames=scores[0])
    out.writeheader()
    out.writerows(scores)
