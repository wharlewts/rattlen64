"""Evaluate the frozen IP2 predictions without pooling observations."""
import argparse
import json
from pathlib import Path

import campaign
import post_study

FIELDS = [(1817, 2), (1817, 3)]


def predict(frozen):
    table = post_study.levels(post_study.post, frozen["thresholds"])
    words = {(r["case"], r["index"]): r["conditional"] for r in table}
    return {k: words[k] for k in FIELDS}


def score(report, frozen, visit):
    if visit < 2 or visit > 7:
        raise ValueError("only held-out visits 2 through 7")
    b = report["blocks"][f"v{visit}:post"]
    expected = predict(frozen)
    totals = dict(frozen=0, logging=0, position=0, both=0)
    context = split = 0
    if b["group"] != "next_post" or len(b["runs"]) != 6:
        raise ValueError("wrong group or incomplete visit")
    for i, r in enumerate(b["runs"]):
        if r["silent"] is not ((i + visit) % 2 == 0):
            raise ValueError("unexpected acquisition order")
        words = campaign.restore(b["group"], r["digest"], report["outputs"][r["digest"]])
        masks = dict(frozen=False, logging=not r["silent"], position=i % 2 == 0, both=True)
        deltas = [expected[k] ^ words[k] for k in FIELDS]
        context += sum(bool(d & ~0x400) for d in deltas)
        split += int((deltas[0] ^ deltas[1]) & 0x400 != 0)
        for name, invert in masks.items():
            totals[name] += sum(d != (0x400 if invert else 0) for d in deltas)
    return dict(visit=visit, trials=12, errors=totals, context=context, split=split)


def evaluate(initial, repeat, frozen):
    if post_study.freeze(initial) != frozen:
        raise ValueError("discovery record changed")
    for report in (initial, repeat):
        if (report["domain"], report["reset"], report["memory_bytes"],
                report["controller_inputs"]) != ("I_boot", "warm", 8 << 20, "none"):
            raise ValueError("inconsistent campaign scope")
    visits = sorted(int(k[1]) for k in repeat["blocks"] if k.endswith(":post"))
    if not visits or visits != list(range(1, len(visits) + 1)):
        raise ValueError("missing or duplicate visit")
    yield from (score(repeat, frozen, n) for n in visits[1:])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    root = parser.parse_args().directory
    parts = [json.loads((root / f"architecture-{s}.json").read_text())
             for s in ("initial", "repeat", "freeze")]
    print(json.dumps(list(evaluate(*parts)), indent=2))
