"""Synthetic envelope and replay checks. No external loader or runner needed."""
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

from geometry_replay import reduce_inputs
from position_replication import baseline
from test_vipos_qualification import fixture, RUNNER
import vipos_cross as cross


class CrossTests(unittest.TestCase):
    def test_matrix(self):
        old = baseline()["position_images"]
        identities = set()
        for span, study in cross.STUDIES.items():
            for i, name in enumerate(cross.pair(study)):
                raw = cross.PINS[name]
                packaged = cross.images.PINS[name]
                self.assertEqual(raw[2], old[span][i])
                self.assertEqual(cross.pins(cross.STUB, name), (*packaged[:2], raw[3]))
                self.assertEqual(cross.pins(cross.ELF, name), (*raw[:2], raw[4]))
                identities.update((*raw[2:], packaged[2]))
                for kind in cross.KINDS:
                    info = cross.manifest(kind)["profiles"][name]
                    self.assertEqual(info["rom_sha256"], cross.pins(kind, name)[2])
                    self.assertEqual(info["words"], 433)
                    self.assertEqual(info["payload_rom_offset"], 4096 if kind == cross.STUB else 0x1960)
                    rows = cross.cases(kind, study)
                    self.assertEqual([(r["id"], r["index"]) for r in rows], study.keys)
                    self.assertTrue(all(r["mode"] == "discovery" and
                                        f"vipos_cross.py {kind} {span}" in r["replay_cmd"] for r in rows))
        self.assertEqual(len(identities), 16)

    def test_synthetic_envelopes(self):
        # Distinct markers stand in for each loader. Only the ELF header,
        # payload and cartridge checksums change inside the selected envelope.
        header = struct.pack(">III", 0x80371240, 15, 0x80000400)
        sources = [header.ljust(cross.mkz64.ROM_TOTAL_SIZE, byte) for byte in (b"S", b"E")]
        payload = bytes(range(64))
        for kind, source in zip(cross.KINDS, sources, strict=True):
            rom = cross.exchange(kind, *sources, payload)
            offset = 0x1000 if kind == cross.STUB else 0x1960
            self.assertEqual(rom[:16], source[:16])
            self.assertEqual(rom[24:0x1000], source[24:0x1000])
            self.assertEqual(rom[offset:offset+64], payload)
            self.assertEqual(set(rom[offset+64:0x10000]), {0})
            self.assertEqual(rom[0x10000:], source[0x10000:])
            self.assertEqual(cross.mkz64.compute_cic6102_crc(rom), struct.unpack_from(">II", rom, 16))
            if kind == cross.ELF:
                self.assertEqual(rom[0x1000:0x1900], source[0x1000:0x1900])
                cross.boot.check_payload_envelope(rom, len(payload), cross.digest(payload))
                for off in (0x1900, 0x1950, 0x1960):
                    bad = bytearray(rom)
                    bad[off] ^= 1
                    with self.assertRaises(ValueError):
                        cross.boot.check_payload_envelope(bad, len(payload), cross.digest(payload))
            study = cross.STUDIES["160"]
            with self.assertRaises(ValueError):
                cross.check_image(kind, study, study.group, rom)
            with self.assertRaises(ValueError):
                cross.exchange(kind, *sources, bytes(0xf000))

    @unittest.skipUnless(shutil.which("mips-linux-gnu-gcc"), "needs cross tools")
    def test_discovery_calls(self):
        # These addresses refer only to the two pinned link layouts.
        for kind in cross.KINDS:
            with tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                observe = "-DN64P_OBSERVE" if kind == cross.STUB else ""
                targets = [work / (name+".bin") for name in cross.PINS]
                subprocess.run(["make", "-s", "-f", "Makefile", "-f", "Makefile.vipos",
                                "BUILD_DIR="+tmp, "OBSERVE="+observe, *targets],
                               cwd=cross.images.HERE, timeout=120, check=True)
                for path in targets:
                    silent = path.stem.endswith("-silent")
                    data = path.read_bytes()
                    if cross.digest(data) != cross.pins(kind, path.stem)[1]:
                        self.skipTest("compiler does not reproduce the pinned driver")
                    if kind == cross.STUB:
                        main, record, checkpoint = ((0x2140, 0x11c8, 0x11d0) if silent
                                                     else (0x21a0, 0x1694, 0x169c))
                    else:
                        main, record, checkpoint = ((0x2260, 0x1738, 0x1768) if silent
                                                     else (0x22b0, 0x1770, 0x17a0))
                    self.assertEqual(struct.unpack_from(">II", data, main-0x400+0xb8),
                                     (0x0c000000 | (record >> 2), 0x26100001))
                    self.assertEqual(struct.unpack_from(">II", data, main-0x400+0xe8),
                                     (0x0c000000 | (checkpoint >> 2), 0x02402025))
                    self.assertEqual(struct.unpack_from(">II", data, checkpoint-0x400),
                                     (0x03e00008, 0) if silent else (0x8c820014, 0x14400003))

    def test_wrong_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            manifest = folder / "bundle_manifest.json"
            manifest.write_bytes(cross.canonical(cross.manifest(cross.STUB)))
            with self.assertRaisesRegex(ValueError, "manifest"):
                cross.load(cross.ELF, folder)
            (folder / "next_vipos160.json").write_bytes(b"[]")
            with self.assertRaisesRegex(ValueError, "cases"):
                cross.load(cross.STUB, folder)

    def test_both_warm_panels(self):
        for kind, wrong in (cross.KINDS, cross.KINDS[::-1]):
            results, hashes = [], {}
            for span, study in cross.STUDIES.items():
                with tempfile.TemporaryDirectory() as tmp:
                    folder = Path(tmp)
                    fixture(study, folder, delta=256)
                    # Baseline manifests must never work on the crossover.
                    with self.assertRaisesRegex(ValueError, "metadata"):
                        cross.reconstruct(kind, study, folder, RUNNER)
                    for name, meta in cross.legs(kind, study, RUNNER):
                        path = folder / name / "manifest.json"
                        pre = cross.read(path)
                        pre["rom_sha256"] = meta["rom_sha256"]
                        path.write_bytes(cross.canonical(pre))
                    with self.assertRaisesRegex(ValueError, "metadata"):
                        cross.reconstruct(wrong, study, folder, RUNNER)
                    report = cross.reconstruct(kind, study, folder, RUNNER)
                    self.assertEqual(report["unique_nonces"], 12)
                    self.assertEqual(report["outcome"], "prediction supported")
                    (folder / "summary.json").write_bytes(cross.canonical(report))
                    results.append(cross.verify(kind, study, folder, RUNNER))
                    hashes[span] = [cross.pins(kind, n)[2] for n in cross.pair(study)]
                    (folder / "summary.json").write_bytes(b"{}")
                    with self.assertRaisesRegex(ValueError, "summary"):
                        cross.verify(kind, study, folder, RUNNER)
            reduced = reduce_inputs(results, hashes, {"fixture": RUNNER}, cross.STUDIES, cross.contrast)
            self.assertEqual(set(reduced["series"]["fixture"]), {"160", "240"})


if __name__ == "__main__":
    unittest.main()
