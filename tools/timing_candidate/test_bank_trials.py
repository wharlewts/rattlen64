import unittest

import bank_trials as bank


class BankTrials(unittest.TestCase):
    def test_projection_counts(self):
        report = bank.score()
        self.assertEqual(report["status"], "rejected")
        for projection in ("active", "blank"):
            pair = report["paired"][projection]
            self.assertEqual(pair["hot"]["covered"], 36)
            self.assertEqual(pair["miss"]["covered"], 0)
            self.assertEqual(len(pair["miss"]["rows"]), 36)
            self.assertTrue(all(r["inside"] for r in pair["hot"]["rows"]))
            self.assertEqual(pair["miss"]["missing"], 0)
            self.assertTrue(all(r["inside"] is False for r in pair["miss"]["rows"]))
            first = pair["miss"]["rows"][0]
            self.assertEqual(first["observed"], 103301)
            self.assertEqual(first["gap"], 4873 if projection == "active" else 2617)

    def test_empty_sum(self):
        files = bank.inputs()
        for key in ("pair", "vi"):
            files[key] = files[key].replace(b",00004800,", b",,", 1)
        report = bank.score(files)
        self.assertEqual(report["status"], "invalid")
        for group, total, value in ((report["active_minus_blank"]["hot"], 6, 0),
                                    (report["paired"]["active"]["hot"], 36, 18432)):
            self.assertEqual(group["missing"], 1)
            self.assertEqual(group["covered"], total - 1)
            self.assertEqual(len(group["rows"]), total)
            self.assertIsNone(group["rows"][0]["inside"])
            self.assertEqual(group["rows"][3]["visit"], 2015)
            self.assertEqual(group["rows"][3]["observed"], value)

    def test_phases(self):
        report = bank.score()
        self.assertIsNone(report["observed_initial_tick"])
        rows = [dict(observed=2, band=[1, 3]), dict(observed=3, band=[1, 3])]
        bank.attach_prediction(rows, [1, 3, 1], 3)
        self.assertEqual(rows[0]["matching_phases"], [])
        self.assertEqual(rows[1]["matching_phases"], [1])
        with self.assertRaises(ValueError):
            bank.attach_prediction(rows, [1, 3], 3)
        with self.assertRaises(ValueError):
            bank.attach_prediction(rows, [1, 3, 4], 3)

    def test_visit_split(self):
        vi = bank.score()["active_minus_blank"]
        self.assertEqual(vi["hot"]["covered"], 6)
        self.assertEqual(vi["x13"]["covered"], 0)
        self.assertEqual(vi["x20"]["covered"], 3)
        self.assertFalse(vi["x13"]["positive_prediction"])
        self.assertEqual(vi["x13"]["rows"][0]["gap"], 2398)
        self.assertEqual([(r["visit"], r["repeat"], r["observed"], r["inside"])
                          for r in vi["x20"]["rows"]], [
            (2011, 1, 743, False), (2011, 2, 310, True), (2011, 3, 968, False),
            (2015, 1, 730, False), (2015, 2, 459, True), (2015, 3, -2146, True)])

    def test_missing(self):
        files = bank.inputs()
        for key in ("vi", "pair"):
            lines = files[key].splitlines(keepends=True)
            idx = next(i for i, line in enumerate(lines) if line.startswith(
                b"cv-a0-x13-active," if key == "vi" else b"cq-a0-hot,"))
            del lines[idx]
            files[key] = b"".join(lines)
        report = bank.score(files)
        self.assertEqual(report["status"], "invalid")
        self.assertEqual(report["historical_conflicts"], 16)
        for group, total, hits in ((report["active_minus_blank"]["x13"], 6, 0),
                                   (report["paired"]["active"]["hot"], 36, 34)):
            self.assertEqual(group["expected"], total)
            self.assertEqual(group["missing"], 2)
            self.assertEqual(group["covered"], hits)
            self.assertIsNone(group["rows"][0]["inside"])

    def test_identity(self):
        files = bank.inputs()
        original = files["vi"]
        for data in (original + original.splitlines(True)[1],
                     original.replace(b"cv-a0-hot-active", b"cv-a0-x13-active", 1),
                     original.replace(b"00004800", b"00004801", 1)):
            files["vi"] = data
            self.assertEqual(bank.score(files)["status"], "invalid")

    def test_receipt(self):
        report = bank.score()
        raw = bank.encode(report)
        self.assertTrue(bank.verify(raw, report))
        self.assertFalse(bank.verify(b'{"status":"accepted",' + raw[1:], report))
        for key, value in (("source", "0"*64), ("paired", None), ("historical_conflicts", 16.0)):
            altered = report | {key: value}
            self.assertFalse(bank.verify(bank.encode(altered), report))
        del report["paired"]
        self.assertFalse(bank.verify(bank.encode(report), bank.score()))

    def test_invalid_archive(self):
        files = bank.inputs()
        files["vi"] = b""
        report = bank.score(files)
        self.assertEqual(report["active_minus_blank"]["x20"]["missing"], 6)
        self.assertFalse(bank.verify(bank.encode(report), report))
        files["model"] += b"# changed"
        self.assertEqual(bank.score(files)["status"], "invalid")
