"""Recompute the paired denominators from the archived worker reports."""
from collections import Counter, defaultdict
import json
import unittest

import mutate
import new_holdout


def load(name):
    plan = json.loads((mutate.HERE / (name + ".json")).read_bytes())
    lines = (mutate.HERE / (name + ".jsonl")).read_text().splitlines()
    rows = mutate.checked_results(plan, lines)
    for control in ("base-n64", "base-history"):
        if rows.pop(control)["verdict"] != "survived":
            raise ValueError("base failed")
    return plan, {k: v["verdict"] for k, v in rows.items()}


class Paired(unittest.TestCase):
    def pair(self, old, new, retained, extra, missed, invalid):
        a, x = load(old)
        b, y = load(new)
        self.assertEqual(b["crates_sha256"], new_holdout.AFTER)
        keys = ("id", "crate", "file", "function", "before", "after")
        for left, right in zip(a["mutants"], b["mutants"], strict=True):
            self.assertEqual([left[k] for k in keys], [right[k] for k in keys])
        expected = Counter({("killed", "killed"): retained, ("survived", "killed"): extra,
                            ("survived", "survived"): missed, ("invalid", "invalid"): invalid})
        self.assertEqual(Counter((v, y[k]) for k, v in x.items()), expected)
        return b, y

    def test_previous_panels(self):
        self.pair("architecture-after", "hourly-final-architecture", 90, 7, 107, 2)
        self.pair("hourly-held", "hourly-final-held", 63, 0, 1, 0)

    def test_new_panel(self):
        plan, results = self.pair("new-holdout-before", "new-holdout-after", 12, 37, 19, 3)
        sites = defaultdict(set)
        for edit in plan["mutants"]:
            sites[edit["file"], edit["line"]].add(results[edit["id"]])
        self.assertEqual(Counter(tuple(s) for s in sites.values()),
                         {("killed",): 33, ("survived",): 19, ("invalid",): 3})
