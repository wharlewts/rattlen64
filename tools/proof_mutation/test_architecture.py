"""Offline consistency of the two mutation panels and their model observations."""
from collections import Counter
import json
import unittest

import mutate
import probe_survivors as probes

ROOT = mutate.HERE


def panel(name):
    plan = json.loads((ROOT / f"{name}.json").read_text())
    lines = (ROOT / f"{name}.jsonl").read_text().splitlines()
    return plan, mutate.checked_results(plan, lines)


class Architecture(unittest.TestCase):
    def compare(self, name):
        before, first = panel(name + "-before")
        after, last = panel(name + "-after")
        for a, b in zip(before["mutants"], after["mutants"], strict=True):
            self.assertEqual(a | {"line": b["line"]}, b)
        for key in ("base-history", "base-n64"):
            self.assertEqual((first.pop(key)["verdict"], last.pop(key)["verdict"]),
                             ("survived", "survived"))
        return {k: (first[k]["verdict"], last[k]["verdict"]) for k in first}

    def test_same_sample(self):
        cases = self.compare("architecture")
        self.assertEqual(len(cases), 206)
        changes = {k: v for k, v in cases.items() if v[0] != v[1]}
        self.assertEqual(changes, {k: ("survived", "killed") for k in
                                  ("vi_ai-E3", "bus-E2", "n64-N1", "n64-N3")})
        self.assertEqual(Counter(v[1] for v in cases.values()),
                         {"survived": 114, "killed": 90, "invalid": 2})

    def test_probe_results(self):
        _, proofs = panel("architecture-before")
        wanted = {key for key, row in proofs.items()
                  if row["verdict"] == "survived" and not key.startswith("base-")}
        wanted.add("baseline")
        rows = [json.loads(line) for line in
                (ROOT / "architecture-probes.jsonl").read_text().splitlines()]
        self.assertEqual(len(rows), len(wanted))
        self.assertEqual({r["id"] for r in rows}, wanted)
        self.assertEqual((rows[0]["id"], rows[0]["failures"]), ("baseline", []))
        totals = Counter()
        for row in rows:
            self.assertRegex(row["runner_sha256"], "^[0-9a-f]{64}$")
            self.assertEqual(row["attempts"], 88)
            seen = set()
            for f in row["failures"]:
                key = (f["group"], f["pipeline"])
                self.assertNotIn(key, seen)
                seen.add(key)
                self.assertIn(key[0], probes.run.PLATFORM)
                self.assertIs(type(key[1]), bool)
                totals[f["status"]] += 1
                if f["status"] == "wrong_word":
                    self.assertEqual(f["expected"], probes.run.EXPECTED[f["case"], f["index"]])
                    self.assertNotEqual(f["expected"], f["actual"])
        self.assertEqual(totals, {"wrong_word": 85, "incomplete": 616})
        self.assertEqual(sum(bool(r["failures"]) for r in rows), 24)

    def test_held_out_edits(self):
        from held_witness import EXPECTED

        sampled, _ = panel("architecture-before")
        held, _ = panel("held-before")
        def sites(plan):
            return {(r["file"], r["line"]) for r in plan["mutants"]}
        self.assertFalse(sites(sampled) & sites(held))
        outcomes = self.compare("held")
        self.assertEqual(Counter(outcomes.values()), {
            ("killed", "killed"): 29,
            ("survived", "killed"): 22,
            ("survived", "survived"): 13,
        })
        data = json.loads((ROOT / "held-witness.json").read_text())
        self.assertEqual(data["base"], EXPECTED)
        self.assertEqual(set(data["changes"]),
                         {k for k, v in outcomes.items() if v[1] == "survived"})
        self.assertEqual([k for k, v in data["changes"].items() if not v], ["held-041"])
        for changes in data["changes"].values():
            for field, value in changes.items():
                self.assertNotEqual(EXPECTED[field], value)

    def test_cross_build(self):
        import csv
        def load(name):
            lines = (ROOT / f"architecture-{name}.jsonl").read_text().splitlines()
            self.assertEqual(len(lines), 119)
            return {r["id"]: r for r in map(json.loads, lines)}

        first, second = load("probes"), load("published")
        self.assertEqual(len(first), 119)
        self.assertEqual(first.keys(), second.keys())
        changed = []
        for key in first:
            a, b = first[key], second[key]
            self.assertEqual(b["attempts"], 88)
            for x, y in zip(a["failures"], b["failures"], strict=True):
                if x != y:
                    self.assertEqual(key, "vr4300-N4")
                    self.assertEqual(x | {"actual": x["actual"] + 16}, y)
                    changed.append((x["group"], x["pipeline"]))
        self.assertCountEqual(changed, [(g, m) for g in ("next_edge", "next_fp") for m in (True, False)])
        originals = json.loads((ROOT / "architecture-images.json").read_text())
        with (ROOT.parents[1] / "docs/validation/architecture-model.csv").open() as stream:
            published = {r["profile"]: r["sha256"] for r in csv.DictReader(stream)
                         if r["build"] == "build" and not r["profile"].endswith("-silent")}
        self.assertEqual(set(originals), set(published))
        runs = json.loads((ROOT / "architecture-cop1.json").read_text())["runs"]
        self.assertEqual(len(runs), 24)
        cases = set()
        for r in runs:
            source = originals if r["build"] == "debian" else published
            self.assertEqual(r["sha256"], source[r["group"]])
            sample = first if r["build"] == "debian" else second
            observed = sample["vr4300-N4"]["failures"]
            self.assertIn({k: r[k] for k in observed[0]}, observed)
            cases.add((r["round"], r["build"], r["group"], r["pipeline"]))
        self.assertEqual(len(cases), 24)

    def test_silent_observers(self):
        import csv
        with (ROOT.parents[1] / "docs/validation/architecture-model.csv").open() as stream:
            images = {r["profile"]: r["sha256"] for r in csv.DictReader(stream)
                      if r["build"] == "build"}
        panels = {}
        for suffix in ("published", "silent"):
            lines = (ROOT / f"architecture-{suffix}.jsonl").read_text().splitlines()
            self.assertEqual(len(lines), 119)
            panels[suffix] = {r["id"]: r for r in map(json.loads, lines)}
        a, b = panels.values()
        self.assertEqual(a.keys(), b.keys())
        differences = Counter()
        for key in a:
            self.assertEqual(b[key]["attempts"], 88)
            for x, y in zip(a[key]["failures"], b[key]["failures"], strict=True):
                if x != y:
                    differences[key] += 1
                    self.assertEqual(x | {"actual": y["actual"]}, y)
        self.assertEqual(differences, {"vi_ai-E9": 2, "vr4300-N4": 4})
        repeated = json.loads((ROOT / "architecture-observer.json").read_text())
        self.assertEqual(set(repeated), set(differences))
        nonces = set()
        for key, result in repeated.items():
            counts = Counter()
            for r in result["runs"]:
                name = r["group"]
                counts[name, r["pipeline"]] += 1
                self.assertEqual(images[name], r["sha256"])
                self.assertNotIn(r["nonce"], nonces)
                nonces.add(r["nonce"])
                prior = (b if name.endswith("-silent") else a)[key]["failures"]
                self.assertIn({k: r[k] for k in prior[0]} | {"group": name.removesuffix("-silent")}, prior)
            self.assertEqual(len(counts), 8)
            self.assertEqual(set(counts.values()), {8})

    def test_final_contract_tree(self):
        _, jobs = panel("architecture-after")
        expected = {k for k, row in jobs.items()
                    if row["verdict"] == "survived" and not k.startswith("base-")}
        expected.add("baseline")
        original = {r["id"]: r for r in map(json.loads,
                    (ROOT / "architecture-published.jsonl").read_text().splitlines())}
        rows = list(map(json.loads, (ROOT / "architecture-final.jsonl").read_text().splitlines()))
        self.assertEqual(len(rows), len(expected))
        self.assertEqual({r["id"] for r in rows}, expected)
        for r in rows:
            self.assertEqual(r["attempts"], 88)
            self.assertEqual(r["failures"], original[r["id"]]["failures"])
        self.assertEqual(sum(bool(r["failures"]) for r in rows), 22)
