"""Offline controls using a one-record probe and no console software."""
from hashlib import sha256
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
import zlib

from . import __main__ as replay
from . import freeze, score

ROW = (1, 4000, 6, 0, 0, 0, 0x17, 0x11)
DONE = (b"NEMU64_DONE reason=emux_exit steps=78 final_pc=0xFFFFFFFF80000670 "
        b"status=0x34000000 cause=0x00000008 epc=0xFFFFFFFF80000FF4 "
        b"vi_intr=0 sp_task=0 cic_seed=0x3F\n")
ARCHIVE = {"engines": {"rattlen64": {
    "nonce": "000000000000002a", "records": 1, "status": "block",
    "records_sha256": sha256(bytes.fromhex(
        "0000000100000fa0000000060000000000000000000000000000001700000011")).hexdigest(),
    "self_diffs": [{"seq": 1, "case": [4000, 6], "predicted": "0x11", "observed": "0x17"}],
}}}
CASE = dict(group="cop0", profile="test", rom_sha256="a" * 64,
            baseline=dict(steps=78, records=1, mode_detected="observe", verdict="observe-diffs",
                          records_sha256=ARCHIVE["engines"]["rattlen64"]["records_sha256"]))


def block(row=ROW, echo=42, reset=0, count=1, nonce=42, trailer=b"END!"):
    data = struct.pack(">3IQ7I8IQ", 0x4E363450, 1, 96, nonce, reset, 8388608,
                       count, 0, 2, 0, 0, *row, echo) + trailer
    return data + struct.pack(">I", zlib.crc32(data))


def log(**kwargs):
    return b"N64P " + block(**kwargs).hex().encode() + b"\n\n" + DONE


def result(data, code=0):
    return score.compare(CASE, ARCHIVE, code, data, 42)


class Probe(unittest.TestCase):
    def test_exact_and_steps(self):
        self.assertEqual(result(log())["status"], "exact")
        moved = result(log().replace(b"steps=78", b"steps=79"))
        self.assertEqual((moved["status"], moved["fields"]), ("metadata-mismatch", ["steps"]))

    def test_transport_failures(self):
        for data in (log() + DONE, DONE + log(), b"RATTLEN64_PIPELINE enabled\n" + log(),
                     log().replace(b"steps=78", b"steps=50000001"), log().replace(b"78 ", b"+78 "),
                     log().replace(b"N64P ", b"N64P  "), log().replace(b"N64P ", b"N64P 0"),
                     log()[:25] + b"\ngap\nN64P " + log()[25:], log()[:-100], log()[:-1], b"unexpected\n" + log(), b""):
            with self.subTest(data=data):
                self.assertEqual(result(data)["status"], "invalid-transport")

    def test_resealed_malformed(self):
        for kwargs in (dict(reset=1), dict(count=2), dict(echo=43), dict(nonce=43),
                       dict(row=(2, *ROW[1:])), dict(trailer=b"FAIL")):
            with self.subTest(kwargs=kwargs):
                self.assertEqual(result(log(**kwargs))["status"], "invalid-transport")
        for data in (block()[:-4] + bytes(4), block()[:-1], block() * 100):
            with self.assertRaises(ValueError):
                score.decode(data, 42)

    def test_timeouts_are_not_observations(self):
        self.assertEqual(result(log(), None), {"status": "host-timeout"})
        self.assertEqual(result(log(), 1), {"status": "runner-error"})
        limit = DONE.replace(b"emux_exit steps=78", b"budget steps=50000000")
        self.assertEqual(result(limit), {"status": "step-limit", "steps": 50000000})

    def test_deltas_and_peer_hash(self):
        actual = (*ROW[:6], 0x77, 0x11)
        original = ARCHIVE["engines"]["rattlen64"]
        archive = dict(engines=dict(rattlen64=original, good=original,
                                    bad=dict(original, records_sha256="0" * 64)))
        changed = score.compare(CASE, archive, 0, log(row=actual), 42)
        self.assertEqual(changed["status"], "record-mismatch")
        self.assertEqual(changed["changes"], [dict(before=ROW, after=actual, peers={"good": "before"})])
        archive["engines"]["rattlen64"] = dict(original, records_sha256="0" * 64)
        self.assertIsNone(score.localize(archive, [actual]))
        self.assertIsNone(score.localize(ARCHIVE, [actual, actual]))

    def test_auto_mode(self):
        zero = (*ROW[:6], 0, 0)
        self.assertEqual(score.observation("rsp", 78, [zero])["verdict"], "matched")
        self.assertEqual(score.observation("cop0", 78, [zero])["verdict"], "complete")


class Inputs(unittest.TestCase):
    def test_image(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "wave2_cop0/build/test.z64"
            path.parent.mkdir(parents=True)
            rom = bytearray(0x101000)
            rom[:4] = bytes.fromhex("80371240")
            rom[8:12] = bytes.fromhex("80000400")
            rom[0x1274:0x127c] = bytes.fromhex("0800019d00000000")
            rom[0x1400:0x1410] = bytes.fromhex("240800004280006003e0000801001025")
            path.write_bytes(rom)
            case = dict(CASE, detector_pc="0x80000804", buffer="0x80000c00",
                        rom_sha256=freeze.digest(rom))
            self.assertEqual(freeze.image(Path(tmp), case), rom)
            for bad in (dict(rom_sha256=""), dict(buffer="0x80800000"), dict(profile="../test"),
                        dict(detector_pc="0x80000808")):
                with self.assertRaises(ValueError):
                    freeze.image(Path(tmp), case | bad)

    def test_archive_pin(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "sweep_all.py"
            path.write_text("# changed")
            with self.assertRaisesRegex(ValueError, "archive changed"):
                freeze.pinned(Path(tmp), path.name)

    def test_raw_metadata(self):
        with TemporaryDirectory() as tmp:
            d = Path(tmp) / "cop0/test"
            d.mkdir(parents=True)
            (d / "stdout").write_bytes(log())
            (d / "stderr").write_bytes(b"")
            stamp = "2026-01-01T00:00:00+00:00"
            meta = dict(nonce="000000000000002a", exit=0, start=stamp, end=stamp)
            path = d / "meta.json"
            path.write_bytes(freeze.encode(meta))
            args = (Path(tmp), (CASE, ARCHIVE))
            seen = set()
            self.assertEqual(replay.score(*args, seen, "archived")["status"], "exact")
            with self.assertRaisesRegex(ValueError, "repeated"):
                replay.score(*args, seen, "archived")
            with self.assertRaisesRegex(ValueError, "lane"):
                replay.score(*args, set(), "fresh")
            for bad in (dict(exit=False), dict(exit="0"), dict(nonce="+00000000000002a")):
                path.write_bytes(freeze.encode(meta | bad))
                with self.assertRaises(ValueError):
                    replay.score(*args, set(), "archived")
            path.write_text(json.dumps(meta))
            with self.assertRaisesRegex(ValueError, "metadata"):
                replay.score(*args, set(), "archived")

    def test_metadata_types(self):
        with TemporaryDirectory() as tmp:
            d = Path(tmp) / "cop0/test"
            d.mkdir(parents=True)
            stamp = "2026-01-01T00:00:00+00:00"
            meta = dict(nonce="000000000000002a", exit=0, start=stamp, end=stamp)
            for data in (123, None, [{}], meta | {"nonce": 42}, meta | {"start": False},
                         meta | {"end": []}):
                with self.subTest(data=data), self.assertRaises(ValueError):
                    (d / "meta.json").write_bytes(freeze.encode(data))
                    replay.score(Path(tmp), (CASE, ARCHIVE), set(), "archived")


class Totals(unittest.TestCase):
    def test_partial_matches_and_unresolved(self):
        def record(profile, count, changes):
            return dict(group="cop0", profile=profile, status="record-mismatch",
                        actual=dict(records=count, records_sha256="a" * 64), changes=changes)

        totals = score.summary([record("a", 4, [{"before": ROW}]), record("b", 7, None),
                                dict(group="cop0", profile="c", status="host-timeout")])
        self.assertEqual(totals["same_records"], 3)
        self.assertEqual(totals["changed_records"], 1)
        self.assertEqual(totals["unresolved_records"], 7)
        self.assertEqual(totals["decoded"], 11)
        self.assertEqual(totals["exact_records"], 0)
