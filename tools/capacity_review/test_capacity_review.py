"""Generated controls and long logs. No private assets or runner required."""
from argparse import Namespace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.capacity_review import __main__ as review
from tools.capacity_review import corroborate
from tools.commercial_sweep import digest, encoded, identity, receipt

START = "2026-01-01T00:00:00+00:00"
SHORT = "2026-01-01T00:00:01+00:00"
LONG = "2026-01-01T00:00:02+00:00"


class Catalog(unittest.TestCase):
    def test_literal_no_execution(self):
        self.assertEqual(review.rom_root(b'ROM_DIR = Path("games")\nraise RuntimeError()'),
                         Path("games"))
        for expr in ('Path(1)', 'Path(str("games"))', 'Path("a")\nROM_DIR = Path("b")', '"a"'):
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                review.rom_root(("ROM_DIR = " + expr).encode())

    def test_regions_and_guards(self):
        ares = ('  if(id == "NAA") {eeprom = 2_KiB;}\n'
                '  if(id == "NAB" && japan) {eeprom = 2_KiB;}\n'
                '  if(id == "NAC") {eeprom = 2_KiB;}')
        cen = '\n'.join('  {"' + key + '", "EJ", CART_DB_SAVE_TYPE_EEPROM_16KBIT, "x"},'
                        for key in ("NAA", "NAB", "NAC"))
        rust = ('match game_id { "NAA" | // "NAC"\n"NAB" => { vec![SaveTypes::Eeprom16k] } }')
        self.assertEqual(review.consensus(ares, cen, rust), {"NAAE", "NAAJ"})
        with self.assertRaises(ValueError):
            review.consensus(ares, cen, rust.replace("=>", "if japan =>"))


def synthetic(steps, cap, vi=2, seed=63):
    lines = [f"C1 {steps} 1 {cap} 0 {seed}"]
    lines += [f"MI {bit} 0 0 0" for bit in range(6)]
    lines += [f"IP {bit} 0" for bit in range(8)]
    lines += [f"END {steps} {vi} " + " ".join(["0"] * 20)]
    return ("\n".join(lines) + "\n").encode()


def inventory(root):
    ids = ["NMV"] + [f"N{i:02d}" for i in range(1, 13)]
    catalogs = {
        "ares.cpp": "\n".join('  if(id == "' + code + '") {eeprom = 2_KiB;}' for code in ids),
        "cen.c": "\n".join('  {"' + code + '", "EJ", CART_DB_SAVE_TYPE_EEPROM_16KBIT, "X"},'
                           for code in ids),
        "gopher.rs": 'match game_id { "' + '" | "'.join(ids) + '" => { vec![SaveTypes::Eeprom16k] } }',
    }
    for name, text in catalogs.items():
        (root / name).write_text(text)
    plan = dict(catalogs={name: digest(root / name) for name in catalogs}, cases={})
    pad = root / "pad"
    pad.write_bytes(b"")
    records = {}
    for i, code in enumerate([c + "E" for c in ids] + ["NMVP"]):
        slug = "mario_party_3" if i == 0 else f"game{i}"
        rom = root / slug
        rom.write_bytes(bytes.fromhex("80371240") + b"x" * 55 + code.encode() + b"y")
        cap = 16 if i == 0 else 4
        records[slug] = dict(rom=rom, rom_sha256=digest(rom), pad=pad, pad_sha256=digest(pad),
                             pad_size=0, source="swarm_attract", controller_mask=1, cic_seed=63,
                             cic="CIC-6102", tv=1, eeprom=cap, historical_status="unknown",
                             wave4=None, wave5=None, original=dict(status="unknown", vi=0,
                                                                  sp_tasks_run=0, rdp_cmds=0))
        if i < 13:
            plan["cases"][slug] = dict(id=code, configured=cap, tv=1, cic="CIC-6102",
                                       rom=digest(rom), pad=digest(pad))
    return records, plan


class Review(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.args = Namespace(primary=base / "primary", repeat=base / "repeat",
                              runs=base / "runs", progress=False, expect_records=None)
        self.args.runs.mkdir()
        self.args.emulators = base
        self.args.runner = base / "runner"
        self.args.runner.write_bytes(b"fixture")
        self.records, self.plan = inventory(base)
        cases = {slug: identity(record) for slug, record in self.records.items()}
        source = dict(runner_sha256=digest(self.args.runner), source_sha256="b" * 64,
                      crates_sha256="c" * 64, build_log_sha256="d" * 64)
        plan = self.plan | dict(utc=START, timeout=7200, vi_limit=10000,
                                runner=source["runner_sha256"])
        path = self.args.runs / "plan.json"
        path.write_bytes(encoded(plan))
        pins = {}
        for label in ("primary", "repeat"):
            root = getattr(self.args, label)
            root.mkdir()
            baseline = root / "plan.json"
            baseline.write_bytes(encoded(dict(cases=cases, provenance=source)))
            pins[label] = digest(baseline)
            for slug, case in cases.items():
                short = None
                for steps in (review.CONTROL, review.FULL):
                    if slug in plan["cases"]:
                        for cap in (4, 16):
                            self.record(slug, steps, cap)
                    folder = root / str(steps) / slug
                    folder.mkdir(parents=True)
                    (folder / "stdout").write_bytes(synthetic(steps, case["eeprom"]))
                    (folder / "stderr").write_bytes(b"")
                    short = receipt(folder, slug, case, pins[label], steps, short)
                    (folder / "receipt.json").write_bytes(encoded(short))
        for mock in (patch.multiple(review, PLAN=digest(path), BASELINES=pins,
                                    load_records=lambda args: self.records),
                     patch.object(review.sweep, "provenance", return_value=source.copy())):
            mock.start()
            self.addCleanup(mock.stop)

    def record(self, slug="mario_party_3", steps=review.FULL, cap=4, content=None, error=b"", **changes):
        key = f"{slug}.{cap}.{steps}."
        raw = content if content is not None else synthetic(steps, cap)
        start, end = (START, SHORT) if steps == review.CONTROL else (SHORT, LONG)
        meta = dict(start=start, end=end, exit=0, stdout=sha256(raw).hexdigest(),
                    stderr=sha256(error).hexdigest())
        for suffix, data in (("json", encoded(meta | changes)), ("stdout", raw), ("stderr", error)):
            (self.args.runs / (key + suffix)).write_bytes(data)

    def test_real_cohort_and_declaration(self):
        spec = corroborate.specification(self.args)
        self.assertEqual(len(spec["jobs"]), 52)
        self.assertEqual({job["slug"] for job in spec["jobs"].values()},
                         {"mario_party_3"} | {f"game{i}" for i in range(1, 13)})
        self.assertNotIn("game13", self.plan["cases"])
        self.assertEqual(review.review(self.args)["plan"]["cases"]["mario_party_3"]["id"], "NMVE")

    def test_region_and_plan_identity(self):
        rom = self.records["game13"]["rom"]
        rom.write_bytes(rom.read_bytes()[:62] + b"Jy")
        with self.assertRaisesRegex(ValueError, "catalog cohort mismatch"):
            review.review(self.args)
        rom.write_bytes(rom.read_bytes()[:62] + b"Py")
        self.plan["cases"]["game2"]["rom"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "catalog cohort mismatch"):
            review.derive(self.args, self.plan)

    def test_cohort_size_and_positive_control(self):
        for slug, capacity in (("mario_party_3", 4), ("game1", 16)):
            self.records[slug]["eeprom"] = self.plan["cases"][slug]["configured"] = capacity
            with self.assertRaisesRegex(ValueError, "catalog cohort mismatch"):
                review.derive(self.args, self.plan)
        self.records, self.plan = inventory(self.args.emulators)
        del self.plan["cases"]["game2"], self.records["game2"]
        with self.assertRaisesRegex(ValueError, "catalog cohort mismatch"):
            review.derive(self.args, self.plan)

    def test_catalog_drift(self):
        (self.args.emulators / "cen.c").write_bytes(b"different")
        with self.assertRaisesRegex(ValueError, "identity mismatch cen"):
            review.review(self.args)

    def test_full_pair_and_integrity(self):
        result = review.review(self.args)
        self.assertEqual((result["verified"], len(result["pairs"])), (52, 26))
        self.assertEqual(result["runs"]["mario_party_3.16.1000000000"]["ordinary_matches"],
                         ["primary", "repeat"])
        self.assertEqual(result["pairs"]["mario_party_3.1000000000"]["changed"], [])
        self.args.expect_records = result["records_sha256"]
        self.record(content=synthetic(review.FULL, 4, vi=3))
        with self.assertRaisesRegex(ValueError, "inventory mismatch"):
            review.review(self.args)
        self.args.expect_records = None
        pair = review.review(self.args)["pairs"]["mario_party_3.1000000000"]
        self.assertEqual(pair["first_window"]["fields"], ["vi"])
        self.assertEqual(pair["metric_changes"]["vi"], [3, 2])

    def test_progress_is_explicit(self):
        (self.args.runs / "mario_party_3.4.1000000000.json").unlink()
        with self.assertRaisesRegex(ValueError, "missing record"):
            review.review(self.args)
        self.args.progress = True
        report = review.review(self.args)
        self.assertEqual((report["verified"], report["status"]), (51, "incomplete-unscored"))
        self.assertNotIn("mario_party_3.1000000000", report["pairs"])
        (self.args.runs / "mario_party_3.4.20000000.json").unlink()
        with self.assertRaisesRegex(ValueError, "missing record"):
            review.review(self.args)

    def test_sidecar_rejections(self):
        for change in (dict(exit=False), dict(exit=0.0), dict(exit=1), dict(extra=0),
                       dict(start=START), dict(end=SHORT), dict(end="2026-01-01T03:00:00+00:00"),
                       dict(start="2026-01-01 00:00:01+00:00"), dict(error=b"warning"),
                       dict(stdout="0" * 64), dict(content=synthetic(review.FULL, 16)),
                       dict(content=synthetic(review.FULL, 4, seed=145)),
                       dict(content=synthetic(review.FULL, 4, vi=1))):
            self.record(**change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                review.review(self.args)

    def test_cross_check_configured_output(self):
        self.record(cap=16, content=synthetic(review.FULL, 16, vi=3))
        with self.assertRaisesRegex(ValueError, "ordinary comparison"):
            review.review(self.args)

    def test_ordinary_availability_and_tamper(self):
        path = self.args.primary / "1000000000" / "mario_party_3"
        path.rename(self.args.primary / "pending")
        result = review.review(self.args)
        self.assertEqual(result["runs"]["mario_party_3.16.1000000000"]["ordinary_matches"], ["repeat"])
        (self.args.repeat / "1000000000/mario_party_3/receipt.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "ordinary comparison"):
            review.review(self.args)

    def test_modified_plan(self):
        (self.args.runs / "plan.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "identity mismatch"):
            review.review(self.args)

    def test_source_drift(self):
        review.sweep.provenance.return_value.update(crates_sha256="0" * 64)
        with self.assertRaisesRegex(ValueError, "source or build mismatch"):
            review.review(self.args)

    def test_extra_logs(self):
        (self.args.runs / "extra.stdout").touch()
        with self.assertRaisesRegex(ValueError, "unexpected run files"):
            review.review(self.args)
