"""Check selection independence and executable predictions without candidate proof outcomes."""
from hashlib import sha256
import json
import re
import unittest

import rdp_transfer as panel
import rdp_transfer_check as check


class Transfer(unittest.TestCase):
    def test_frozen_sites(self):
        frozen = check.release()
        check.relocation(panel.plan(check.HERE.parents[1] / "crates"))
        rows = frozen["mutants"]
        self.assertEqual(len({(m["file"], m["line"]) for m in rows}), 20)
        self.assertEqual([m["id"] for m in rows], [f"rdp-T{i:02}" for i in range(1, 22)])
        self.assertTrue(all(m["before"] != m["after"] and m["annotated"] for m in rows))
        for row in rows:
            row["line"] += 5
        check.relocation(frozen)
        rows[0]["after"] = rows[0]["before"]
        with self.assertRaises(ValueError):
            check.relocation(frozen)

    def test_distinct_from_previous_edits(self):
        prior = set()
        names = ("architecture-after", "new-holdout-after", "architecture-before",
                 "hourly-final-architecture", "rerun-mutants", "baseline-mutants",
                 "new-holdout-before", "fetch-rerun-mutants")
        def key(m):
            return m["file"], m["function"], m["before"].strip(), m["after"].strip()
        for name in names:
            plan = json.loads((check.HERE / (name + ".json")).read_bytes())
            prior.update(key(m) for m in plan["mutants"] if m["crate"] == "rdp")
        edits = {key(m) for m in check.release()["mutants"]}
        self.assertEqual((len(edits), len(prior)), (21, 70))
        self.assertFalse(edits & prior)
        self.assertEqual(len({m[:3] for m in edits} - {m[:3] for m in prior}), 14)

    def test_observations(self):
        rt = (check.HERE / "rdp_transfer.rt").read_bytes()
        fields = re.findall(r'println!\("probe-([\w-]+) ', rt.decode())
        self.assertEqual(len(fields), len(set(fields)))
        self.assertEqual(set(fields), panel.CONTROL.keys())
        self.assertEqual(len(fields), 23)
        output = "\n".join(f"probe-{key} {value}" for key, value in panel.CONTROL.items())
        self.assertEqual(panel.parse(output), panel.CONTROL)
        with self.assertRaises(ValueError):
            panel.parse(output + "\nprobe-nop 1")
        with self.assertRaises(ValueError):
            panel.parse(output.split("\n", 1)[1])
        plan = check.release()
        changes = {m["id"]: panel.expected_changes(i) for i, m in enumerate(plan["mutants"], 1)}
        for delta in changes.values():
            self.assertTrue(delta)
            self.assertTrue(all(v != panel.CONTROL[k] for k, v in delta.items()))
            self.assertFalse(set(delta) & {"nop", "no-write", "sync-irq"})
        report = dict(panel_sha256=panel.FINGERPRINT, crates_sha256=plan["crates_sha256"],
                      witness_sha256=sha256(rt).hexdigest(), changes=changes, base=panel.CONTROL)
        check.check_witness(plan, report)
        del changes["rdp-T04"]["advance"]
        with self.assertRaises(ValueError):
            check.check_witness(plan, report)

    def test_published_witnesses(self):
        trees = {"release": "bbf5e9833d487b22ceefd51fd35a2c8a70ab9dbc19201df5ea3c9628db42ef23",
                 "candidate": "5b7c00fc396a0292d8df0f478468e30bc16e6fd09849ca7c0c7e4ea472e05eb2"}
        observations = []
        for label, digest in trees.items():
            path = check.HERE / f"rdp-transfer-{label}-witness.json"
            report = json.loads(path.read_bytes())
            check.check_witness(dict(check.release(), crates_sha256=digest), report)
            observations.append((report["base"], report["changes"]))
            self.assertEqual(sum(len(v) for v in report["changes"].values()), 24)
            self.assertEqual(len(report["changes"]), 21)
        self.assertEqual(observations[0], observations[1])
