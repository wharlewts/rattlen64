"""Recompute the packaged transfer matrix and check rejection of drift."""
from copy import deepcopy
from hashlib import sha256
from itertools import product
from pathlib import Path
import tempfile
import unittest

import position_transfer as transfer
from vibank import digest


class TransferTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = transfer.load_archive(transfer.ARCHIVE)
        cls.result = transfer.score(cls.report, details=True)

    def test_relabelled_synthetic(self):
        old = transfer.replication
        for data in (old.baseline()["position"], old.read(old.REPEAT)["positions"]):
            report = dict(self.report, positions=data,
                          positions_sha256=sha256(transfer.canonical(data)).hexdigest())
            with self.assertRaisesRegex(ValueError, "reused synthetic"):
                transfer.score(report)

    def test_repeat(self):
        repeat = transfer.load_archive(transfer.REPEAT)
        self.assertEqual(transfer.score(repeat, details=True), self.result)
        def observations(report, mode):
            return [value for spans in report["positions"]["series"].values()
                    for span in spans.values() for values in span[mode].values() for value in values]
        for mode, expected in (("default", 0), ("pipeline", 106)):
            pairs = list(zip(observations(self.report, mode), observations(repeat, mode), strict=True))
            self.assertEqual(len(pairs), 216)
            self.assertTrue(all(a[1] != b[1] for a, b in pairs))
            self.assertEqual(sum(a[0] != b[0] for a, b in pairs), expected)

    def test_outcomes(self):
        result = self.result
        self.assertEqual(result["model_legs"], 432)
        self.assertEqual(result["failed_controls"], 0)
        self.assertEqual(result["unresolved_hardware"], 144)
        self.assertEqual(len(result["misses"]), 1)
        miss = result["misses"][0]
        self.assertEqual(transfer.identity(miss), ("MB116", "240", "silent", 2))
        self.assertEqual(miss["bounds"], [-228]*2)
        self.assertEqual(miss["paired"], [-228]*3)
        self.assertEqual(sum(x["matched"] for x in result["outcomes"].values()), 119)
        self.assertEqual(result["outcomes"]["F240"]["unscored"], 24)
        for timing, span, obs, bank in product("FLM", ("160", "240"), ("normal", "silent"), (2, 3)):
            group = timing + span
            panel = result["panels"][group][f"{obs}-{bank}"]
            failed = int((group, obs, bank) == ("M240", "silent", 2))
            self.assertEqual(panel["changed"], 6)
            self.assertEqual(panel["missed"], failed)
            self.assertEqual(panel["matched"], 0 if group == "F240" else 6-failed)
            self.assertEqual(panel["unscored"], 6 if group == "F240" else 0)

    def test_all_signed_intervals(self):
        data = self.report["positions"]
        seen = set()
        for cell in self.result["cells"]:
            name, span, observer, bank = transfer.identity(cell)
            seen.add(transfer.identity(cell))
            refs = data["series"][name][span]["pipeline"][observer]
            words = [data["vectors"][key] for key, _steps in refs]
            indices = (2, 5, 3, 4) if bank == 2 else (13, 10, 12, 11)
            terms = [[w[10+7*i+3] for w in words] for i in indices]
            raw = [(a-b)-(c-d) for a, b, c, d in product(*terms)]
            self.assertEqual(len(raw), 81)
            self.assertEqual(cell["bounds"], [min(raw), max(raw)])
            self.assertEqual(len(set(raw)), 1)
            if span == "160":
                ok = all(n > 640 if name[0] == "L" else n < 640 for n in raw)
            elif name[0] == "F":
                ok = None
            else:
                ok = all(n < -256 if name[0] == "M" else n > -256 for n in raw)
            self.assertIs(cell["transfer"], ok)
        self.assertEqual(len(seen), 144)

    def test_metadata(self):
        for key, value in (("frozen", "f"*64), ("plan_sha256", "a"*64), ("max_steps", 50000001),
                           ("scope", {}), ("band", 257), ("half_line", "event"),
                           ("position_images", transfer.replication.baseline()["position_images"]),
                           ("runner_sha256", {}), ("positions_sha256", "1"*64)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                transfer.score(dict(self.report, **{key: value}))

    def test_controls_after_rehash(self):
        # Rebuild every digest after corrupting a restoration word, so
        # rejection must come from the decoded controls.
        for mode in ("pipeline", "default"):
            copy = deepcopy(self.report)
            data = copy["positions"]
            refs = data["series"]["MB116"]["240"][mode]["silent"]
            original = refs[1][0]
            words = data["vectors"][original].copy()
            words[-1] = 1
            refs[1][0] = digest(words)
            data["vectors"][refs[1][0]] = words
            copy["positions_sha256"] = sha256(transfer.canonical(data)).hexdigest()
            with self.assertRaisesRegex(ValueError, "position controls"):
                transfer.score(copy)

    def test_missing_leg_or_changed_step(self):
        for fault in ("short", "long", "step", "observer"):
            copy = deepcopy(self.report)
            panel = copy["positions"]["series"]["FB110"]["160"]["default"]
            refs = panel["normal"]
            if fault == "short":
                refs.pop()
            elif fault == "long":
                refs.append(refs[0])
            elif fault == "step":
                refs[0][1] = 50000001
            else:
                panel.pop("silent")
            copy["positions_sha256"] = sha256(transfer.canonical(copy["positions"])).hexdigest()
            with self.assertRaises(ValueError):
                transfer.score(copy)

    def test_batch_requires_complete_inventory(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "inventory"):
                transfer.build(Path(tmp))


if __name__ == "__main__":
    unittest.main()
