"""Offline packet, packaging and warm evidence tests without a boot reference."""
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
import zlib

from geometry_replay import reduce_inputs
from test_viwidth import lines, sample
from vipos import STUDIES, contrast
import vipos_qualification as qa
import vipos_qualification_images as images

RUNNER = "ab" * 32


def packet(study, nonce, words, count):
    data = struct.pack(">3IQ7I", 0x4e363450, 1, 56+40*count, nonce, 1, 8 << 20,
                       count, 0, count+1, int(count == 66), 0)
    for n, key in enumerate(study.keys[:count]):
        data += struct.pack(">8IQ", n+1, *key, 0, 0, 0, words[n], 0, nonce)
    data += b"END!"
    return data + struct.pack(">I", zlib.crc32(data))


def fixture(study, folder, delta=0, bad_at=None):
    for seq, (name, meta) in enumerate(qa.legs(study, RUNNER), 1):
        nonce = 2**32+seq
        leg = folder / name
        leg.mkdir()
        (leg / "manifest.json").write_bytes(qa.canonical(dict(**meta, nonce=f"{nonce:016x}")))
        default = meta["mode"] == "default"
        words = sample(study, delta, default=default)
        if seq == bad_at:
            words[-1] = 1
        data = b"" if default else b"RATTLEN64_PIPELINE enabled\n"
        data += b"RATTLEN64_WARM_PRIMER steps=100\n"
        if not meta["profile"].endswith("-silent"):
            data += lines(b"N64C ", packet(study, nonce, words, 66))
        data += lines(b"N64P ", packet(study, nonce, words, 128))
        data += b"NEMU64_DONE reason=emux_exit steps=3000 end\n"
        (leg / "model.log").write_bytes(data)


class QualificationTests(unittest.TestCase):
    def test_cases(self):
        ids = set()
        for study in STUDIES.values():
            manifest = images.manifest(study)
            self.assertEqual(tuple(manifest["profiles"]), images.pair(study))
            self.assertEqual(len({row["rom_sha256"] for row in manifest["profiles"].values()}), 2)
            self.assertEqual(len({row["kernel_sha256"] for row in manifest["profiles"].values()}), 1)
            rows = images.cases(study)
            expected = [(study.base + j, i) for j, count in enumerate([10]+[7]*16+[6])
                        for i in range(count)]
            self.assertEqual([(row["id"], row["index"]) for row in rows], expected)
            self.assertTrue(ids.isdisjoint(expected))
            ids.update(expected)
            self.assertTrue(all(row["mode"] == "discovery" and
                                row["replay_cmd"].endswith("--warm --repeat 3") for row in rows))

    @unittest.skipUnless(shutil.which("mips-linux-gnu-gcc"), "needs cross tools")
    def test_observer_payloads(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            paths = [work / (name + ext) for name in images.PINS for ext in (".bin", ".dis")]
            subprocess.run(["make", "-s", "-f", "Makefile", "-f", "Makefile.vipos",
                            "OBSERVE=-DN64P_OBSERVE", "BUILD_DIR=" + tmp, *paths],
                           check=True, cwd=images.HERE, timeout=120)
            for study in STUDIES.values():
                for name in images.pair(study):
                    payload = (work / (name + ".bin")).read_bytes()
                    dis = (work / (name + ".dis")).read_text()
                    images.check.check_image(study.name, dis, bytes(4096) + payload)
                    images.check_layout(study, name, payload)
                    entry = 0x1D40 if name.endswith("-silent") else 0x1DA0
                    for pos in (0x254, 0x2A0, entry+0x70, entry+0x98, entry+0x138):
                        bad = bytearray(payload)
                        bad[pos] ^= 1
                        with self.assertRaises(ValueError):
                            images.check_layout(study, name, bad)
                    # An unchecked byte outside the layout still invalidates qualification.
                    size = images.PINS[name][0]
                    bad = payload[:size].ljust(size, b"\0")
                    bad = bad[:-1] + bytes([bad[-1] ^ 1])
                    images.check_layout(study, name, bad)
                    if images.digest(bad) == images.PINS[name][1]:
                        bad = bad[:-1] + bytes([bad[-1] ^ 1])
                    with self.assertRaisesRegex(ValueError, "changed position payload"):
                        images.check_payload(study, name, bad)
                    with self.assertRaises(ValueError):
                        images.check_payload(study, name, payload[:-1])

    def test_manifest_and_schema_fail_before_images(self):
        study = STUDIES["160"]
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            manifest = work / "bundle_manifest.json"
            manifest.write_bytes(qa.canonical(images.manifest(STUDIES["240"])))
            with self.assertRaisesRegex(ValueError, "manifest"):
                images.load(study, work)
            manifest.write_bytes(qa.canonical(images.manifest(study)))
            (work / (study.group+".json")).write_bytes(qa.canonical(images.cases(study)[:-1]))
            with self.assertRaisesRegex(ValueError, "inventory"):
                images.load(study, work)

    def test_replay_compatibility(self):
        reports, hashes = [], {}
        for key, study in STUDIES.items():
            with tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                fixture(study, folder, 256)
                result = qa.reconstruct(study, folder, RUNNER)
                self.assertEqual(result["outcome"], "prediction supported")
                self.assertEqual(result["unique_nonces"], 12)
                (folder / "summary.json").write_bytes(qa.canonical(result))
                reports.append(qa.verify(study, folder, RUNNER))
                hashes[key] = [images.PINS[name][2] for name in images.pair(study)]
                result["band"] += 1
                (folder / "summary.json").write_bytes(qa.canonical(result))
                with self.assertRaises(ValueError):
                    qa.verify(study, folder, RUNNER)
        reduced = reduce_inputs(reports, hashes, {"fixture": RUNNER}, STUDIES, contrast)
        self.assertEqual(set(reduced["series"]["fixture"]), set(STUDIES))

    def test_no_bypassing_default_or_pipeline_failures(self):
        study = STUDIES["240"]
        for bad_at in (None, 1, 6, 7, 12):
            with tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                fixture(study, folder, -257, bad_at)
                expected = "invalid controls" if bad_at else "prediction contradicted"
                self.assertEqual(qa.reconstruct(study, folder, RUNNER)["outcome"], expected)

    def test_warm_session_order(self):
        study = STUDIES["160"]
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            fixture(study, folder)
            for name, meta in list(qa.legs(study, RUNNER))[::3]:
                path = folder / name
                log = path / "model.log"
                rows = log.read_bytes().splitlines(True)
                prefix = 2 if meta["mode"] == "pipeline" else 1
                final = next(i for i, row in enumerate(rows) if row.startswith(b"N64P "))
                log.write_bytes(b"".join(rows[:-1] + [b"\n", rows[-1]]))
                qa.read_leg(study, path, meta, set())
                faults = {
                    "prefix after exit": rows[prefix:] + rows[:prefix],
                    "primer after exit": rows[:prefix-1] + rows[prefix:] + [rows[prefix-1]],
                    "text after exit": rows + [b"extra\n"],
                    "gap before final": rows[:final] + [b"\n"] + rows[final:],
                    "gap in final": rows[:final+1] + [b"extra\n"] + rows[final+1:],
                }
                if prefix == 2:
                    faults["reversed prefix"] = rows[1::-1] + rows[2:]
                    faults["pipeline after exit"] = rows[1:] + [rows[0]]
                if final > prefix:
                    faults["gap in checkpoint"] = rows[:prefix+1] + [b"extra\n"] + rows[prefix+1:]
                for fault, changed in faults.items():
                    log.write_bytes(b"".join(changed))
                    with self.subTest(name=name, fault=fault), self.assertRaises(ValueError):
                        qa.read_leg(study, path, meta, set())

    def test_mixed_identity_and_packets(self):
        study = STUDIES["160"]
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            fixture(study, folder)
            (key, meta), *_ = qa.legs(study, RUNNER)
            path = folder / key
            with self.assertRaises(ValueError):
                qa.read_leg(study, path, dict(meta, rom_sha256="cd"*32), set())
            with self.assertRaises(ValueError):
                qa.read_leg(study, path, meta, {"0000000100000001"})
            log = path / "model.log"
            raw = log.read_bytes()
            for corrupt in (raw.replace(b"steps=100", b"steps=50000001"),
                            raw.replace(b"N64C", b"M64C", 1), raw.replace(b"N64P", b"N64C", 1),
                            raw.replace(b"steps=3000", b"steps=0"), raw + raw):
                log.write_bytes(corrupt)
                with self.assertRaises(ValueError):
                    qa.read_leg(study, path, meta, set())


if __name__ == "__main__":
    unittest.main()
