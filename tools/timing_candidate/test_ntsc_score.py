"""Exercise the frozen historical comparison without ROMs or hardware."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import ntsc_score as score


def invoke(*args):
    return subprocess.run([sys.executable, "-B", score.__file__, *args], capture_output=True)


class NTSC(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cli = invoke()
        if cls.cli.returncode != 1:
            raise AssertionError(cls.cli.stderr)
        cls.data = json.loads(cls.cli.stdout)
        cls.models = cls.data["models"]

    def test_fixture_regression(self):
        # Wave 8 baseline and cadence-only MAE before rounding for display.
        for model, cpu_sum, cp1_sum in (("baseline", 13534, 23747), ("cadence", 15871, 26017)):
            suites = self.models[model]["fixtures"]
            for key, count, total in (("CPU", 42, cpu_sum), ("CP1", 40, cp1_sum)):
                self.assertEqual(suites[key]["exact"], 0)
                self.assertEqual(suites[key]["total"], count)
                self.assertEqual(suites[key]["mae"], total / count)
        self.assertEqual(self.models["cadence"]["fixtures"]["CP1"]["operations"]["DIVS"]["error"], 499)
        self.assertEqual(self.models["contention"]["fixtures"]["CPU"]["operations"]["ADDU"]["error"], -4499)
        self.assertEqual(self.data["release"], "open")
        for model in ("cadence", "contention"):
            self.assertTrue(self.models[model]["rejected"])
            self.assertIn("CP1/ABSD", self.models[model]["misses"])

    def test_holdout_and_matched_contrasts(self):
        pair = self.models["contention"]["projection"]["next_vi_field_timing_geometry"]
        self.assertEqual(len({(s["record"], s["rep"]) for s in pair["samples"]}), 12)
        arms = pair["arms"]
        self.assertEqual([k for k, row in arms.items() if row["holdout"]], ["h_sync_3101"])
        active = arms["scanout"]["operations"]["addu"]
        self.assertTrue(arms["scanout"]["count_inside"])
        self.assertFalse(active["count"]["inside"])  # narrower ADDU band
        self.assertEqual(active["count"]["prediction"], 762667)
        self.assertEqual(active["iterations"]["residuals"][0], -4497)
        div = arms["h_sync_3101"]["operations"]["div.s/zero"]
        self.assertEqual(div["count"]["prediction"], 764639)
        self.assertEqual(div["iterations"]["interval"], [56105, 56106])
        self.assertFalse(div["iterations"]["inside"])
        diff = pair["active_minus_empty"]["div.s/zero"]["iterations"]
        self.assertEqual(diff["observed"][0], -537)
        self.assertEqual(diff["prediction"], -4900)
        self.assertFalse(diff["inside"])

    def test_empty_window_no_wait(self):
        self.assertEqual(score.project("empty_v_video", True), score.project("empty_v_video", False))
        self.assertEqual(score.project("empty_v_video", True)["iterations"], 56494)

    def test_controls_and_single_lost_match(self):
        controls = self.data["archived_controls"]
        self.assertEqual((len(controls["rows"]), controls["exact"], controls["no_vi_exact"]),
                         (228, 191, 114))
        self.assertEqual(controls["rows"]["next_cop1_vi_extended-1/div.s/zero/vi_count"]["error"], -1)
        self.assertFalse(any(x.startswith("archive/") for x in self.models["contention"]["misses"]))
        pred = {k: v["prediction"] for k,v in controls["rows"].items()}
        name = "next_cop1_vi-2/nop/control_count"
        pred[name] += 1
        outcome = score.score_controls(controls["rows"], pred)
        self.assertTrue(outcome[name]["lost_exact"])
        self.assertIn("control/" + name, score.rejection({}, {}, outcome))
        del pred[name]
        with self.assertRaises(ValueError):
            score.score_controls(controls["rows"], pred)

    def test_variable_matches(self):
        row = {"sample/vi_count": dict(observed=865, interval=[865,867], error=1)}
        self.assertFalse(score.rejection({}, {}, score.score_controls(row, {"sample/vi_count": 867})))
        row["sample/vi_count"]["error"] = 0
        self.assertTrue(score.rejection({}, {}, score.score_controls(row, {"sample/vi_count": 867})))

    def test_paired_miss(self):
        profile = "next_vi_field_timing_geometry"
        self.assertIn(profile + "/active_minus_empty/addu/iterations", self.models["contention"]["misses"])
        # Use real arm extrema. The two DIV.S minima/maxima occurred in different samples.
        def prediction(arm, contention):
            counts = {"scanout": 55946, "empty_v_video": 56485, "h_sync_3101": 56106}
            return dict(iterations=counts[arm], count=764639 if arm == "h_sync_3101" else 762667)

        with patch.object(score, "project", prediction):
            model = score.report(None)["models"]["contention"]
        for arm in ("scanout", "empty_v_video"):
            self.assertNotIn(f"{profile}/{arm}/div.s/zero/iterations", model["misses"])
        self.assertIn(f"{profile}/active_minus_empty/div.s/zero/iterations", model["misses"])

    def test_new_warm_replays(self):
        for key, exact, inside, lost in [("baseline",193,213,5), ("cadence",193,213,5),
                                         ("contention",195,214,3)]:
            warm = self.models[key]["warm"]
            self.assertEqual((warm["exact"], warm["inside"], warm["lost_exact"]), (exact, inside, lost))
            self.assertEqual((len(warm["rows"]), warm["no_vi_exact"], warm["lost_parent"]), (228,114,0))
        name = "next_cop1_vi-2/mul.s/vi_count"
        self.assertTrue(self.models["cadence"]["warm"]["rows"][name]["inside"])
        self.assertIn("control/" + name, self.models["cadence"]["misses"])
        self.assertNotIn("control/" + name, self.models["contention"]["misses"])
        original = score.warm_run

        def absent(model):
            rows = original(model)
            if model == "contention":
                del rows[name]
            return rows

        with patch.object(score, "warm_run", absent), self.assertRaisesRegex(ValueError, "control IDs"):
            score.report(None)

    def test_binary_substitution(self):
        capture = Path(score.__file__).with_name("ntsc_capture.py")
        wrong = Path(sys.executable)
        result = subprocess.run([sys.executable, "-B", capture, ".", "--baseline", wrong,
                                 "--cadence", wrong, "--contention", wrong], capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"baseline runner digest mismatch", result.stderr)

    def test_source_substitution(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "maraca.toml").write_text("different source")
            result = invoke("--source-root", tmp)
            self.assertEqual(result.returncode, 2)
            self.assertIn(b"baseline source digest mismatch", result.stderr)

    def test_strict_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            path.write_bytes(self.cli.stdout)
            self.assertEqual(invoke("--verify", path).returncode, 1)
            for change in ("missing", "duplicate", "relabel", "boolean", "identity"):
                with self.subTest(change=change):
                    original = self.cli.stdout
                    modified = {
                        "missing": original.replace(b'"count_inside": true,', b'', 1),
                        "duplicate": original.replace(b'"exact": 191,', b'"exact": 191, "exact": 191,', 1),
                        "relabel": original.replace(b'"pipeline"', b'"default"', 1),
                        "boolean": original.replace(b'"error": 0,', b'"error": false,', 1),
                        "identity": original.replace(b'"source_sha256": "', b'"source_sha256": "0', 1),
                    }[change]
                    self.assertNotEqual(original, modified)
                    path.write_bytes(modified)
                    self.assertEqual(invoke("--verify", path).returncode, 2)
            path.write_bytes(self.cli.stdout)
            self.assertEqual(invoke("--verify", path).returncode, 1)


if __name__ == "__main__":
    unittest.main()
