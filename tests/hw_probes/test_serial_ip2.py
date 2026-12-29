"""Serial IP2 checks against synthetic histories and the archived six resets."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

import repeat_ip2 as repeat
import serial_ip2 as serial


ARCHIVE = Path(__file__).resolve().parents[2] / "docs/validation/hourly-repeat.json"


def fixture():
    words = repeat.EXPECTED.copy()
    for row in repeat.rows(words.copy()):
        words[row["case"], row["index"]] = row["later"]
    return words


class SerialTests(unittest.TestCase):
    def test_lags_and_runs(self):
        constant = serial.sequence("1"*24)
        self.assertEqual(constant["runs"], {"1": [24], "0": []})
        self.assertEqual(constant["fixed"], ["111"]*8)
        self.assertEqual(constant["lag8"]["counts"]["11"], 16)
        alternating = serial.sequence("01"*12)
        self.assertEqual(alternating["lag1"]["flips"], 23)
        self.assertEqual(alternating["alternating_triples"], 22)
        self.assertEqual(alternating["fixed_changed"], 0)
        self.assertEqual(alternating["lag16"]["flips"], 0)
        middle = serial.sequence("0"*8+"1"*8+"0"*8)
        self.assertEqual(middle["runs"]["0"], [8, 8])
        self.assertEqual(middle["lag8"]["flips"], 16)
        self.assertEqual(middle["lag16"]["flips"], 0)
        self.assertEqual(middle["fixed_alternating"], 8)
        for bad in ("0"*23, "1"*25, "2"*24):
            with self.assertRaises(ValueError):
                serial.sequence(bad)

    def test_control_and_context_failures(self):
        words = fixture()
        self.assertTrue(serial.run_stats(words)["eligible"])
        words[2500,2] ^= repeat.IP2
        words[2504,0] ^= 1
        run = serial.run_stats(words)
        self.assertFalse(run["eligible"])
        self.assertEqual(run["controls_failed"], [[2500,2]])
        self.assertEqual(run["context_failed"], [[2504,0]])
        self.assertEqual(run["departures"], [])
        a = run["targets"]["A"]
        self.assertEqual(a["fixed"][0], "0?0")
        self.assertEqual(a["lag1"]["invalid"], 2)
        self.assertEqual(a["lag8"]["invalid"], 2)
        self.assertEqual(a["lag16"]["invalid"], 0)
        self.assertEqual(a["runs"]["0"], [8, 15])
        self.assertEqual(a["invalid_triples"], 3)
        self.assertEqual(a["fixed_alternating"], 0)

    def test_exact_positions(self):
        words = fixture()
        for cid, col in ((2500,4), (2504,4), (2508,5)):
            words[cid,col] ^= repeat.IP2
        run = serial.run_stats(words)
        d = run["targets"]["D"]
        self.assertEqual(d["adjacent"], ["10","10","01"])
        self.assertEqual(d["fixed"][0:2], ["110","001"])
        self.assertEqual(d["lag8"]["counts"]["11"], 1)
        self.assertEqual(d["lag8"]["flips"], 2)
        self.assertEqual(run["departures_by_case"], [1,0,0,0]*3)
        self.assertEqual(3, len(run["departures"]))

    def test_cross_block(self):
        previous = serial.report([ARCHIVE])["blocks"][0]
        current = deepcopy(previous)
        self.assertFalse(serial.compare(previous, current)["normal"]["changes"])
        current["silent"]["targets"]["A"]["histories"][13] = "000"
        current["normal"]["targets"]["D"]["histories"][0] = "0?1"
        current["normal"]["eligible"] = False
        changes = serial.compare(previous, current)
        self.assertEqual(changes["silent"]["changes"], [dict(
            case=2506, index=8, target="A", before="011", after="000", delta=-2)])
        self.assertFalse(changes["normal"]["eligible"])
        self.assertIsNone(changes["normal"]["changes"][0]["delta"])

    def test_archive(self):
        result = serial.report([ARCHIVE])
        self.assertEqual(result["unresolved_trials"], 720)
        self.assertFalse(result["consecutive_blocks"])
        visit, = result["blocks"]
        self.assertEqual(visit["sha256"], "dbf696d4765917c4a2833a9763d06c9e3d45c73ebda4aacb1793092b9908c3ed")
        rows = list(serial.table(result))
        self.assertEqual([r["run"] for r in rows], list(range(1,7)))
        self.assertTrue(all(r["eligible"] for r in rows))
        self.assertEqual([r["model_differences"] for r in rows], [56,55,54,51,56,54])
        self.assertEqual([r["fixed_changed"] for r in rows], [4,1,0,5,2,4])
        self.assertEqual([r["fixed_alternating"] for r in rows], [2,1,0,2,0,2])
        self.assertEqual([r["adjacent_flips"] for r in rows], [1,0,0,2,0,0])
        self.assertEqual([r["lag8_flips"] for r in rows], [6,2,0,7,2,6])
        self.assertEqual([r["lag16_flips"] for r in rows], [2,0,0,3,2,2])
        self.assertEqual(visit["normal"]["runs"], [1,3,5])
        self.assertEqual(visit["silent"]["runs"], [2,4,6])
        originals = repeat.report(json.loads(ARCHIVE.read_text()))
        for run, ref in zip(visit["runs"], originals, strict=True):
            self.assertEqual(sum(run["departures_by_case"]), sum(
                ref[split]["errors"]["later"] for split in ("train","held")))
            for tag, t in run["targets"].items():
                self.assertEqual(t["raw_ip2"], ref["within_reset"][tag]["bits"])
                self.assertEqual(t["lag1"]["flips"], ref["within_reset"][tag]["flips"])
                self.assertTrue(all(n == 1 for n in t["runs"]["1"]))
                self.assertTrue(all(pattern.count("1") < 2 for pattern in t["fixed"]))

    def test_archive_integrity(self):
        with self.assertRaises(ValueError):
            serial.report([ARCHIVE,ARCHIVE])
        for bad in ("scope","nonce","observer","drift","digest","count","image"):
            data = json.loads(ARCHIVE.read_text())
            block = data["blocks"]["within:repeat"]
            first = block["runs"][0]
            if bad == "scope":
                data["reset"] = "cold"
            elif bad == "nonce":
                data["unique_nonces"] = 5
            elif bad == "observer":
                first["silent"] = True
            elif bad == "drift":
                block["varying"].pop()
            elif bad == "digest":
                data["outputs"][first["digest"]][0][3] ^= 1
            elif bad == "count":
                first["unresolved"] += 1
            else:
                block["rom_sha256"].reverse()
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                serial.analyze(data)


if __name__ == "__main__":
    unittest.main()
