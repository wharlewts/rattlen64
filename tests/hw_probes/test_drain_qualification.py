"""Offline next_drain qualification with generated fixtures. Never accesses a device."""
from copy import deepcopy
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import zlib

import drain_qualification as q
from drain_qualification import digest, images, predictions, probe
from test_drain_ip2 import control_words

NONCE = 0x13579bdf2468ace0


def packet(values, nonce, cp=False):
    count = 50 if cp else 98
    blob = bytearray(struct.pack(">3IQ7I", 0x4e363450, 1, 56+40*count, nonce, 1, 8 << 20,
                                 count, 0, count+1, int(cp), 0))
    for seq, (cid, index) in enumerate(probe.KEYS[:count], 1):
        blob.extend(struct.pack(">8IQ", seq, cid, index, 0, 0, 0, values[cid, index], 0, nonce))
    blob.extend(b"END!")
    blob.extend(struct.pack(">I", zlib.crc32(blob)))
    return blob


def window(silent=False, nonce=NONCE, values=None):
    data = bytearray(24576)
    values = values if values is not None else control_words()
    blob = packet(values, nonce)
    data[:len(blob)] = blob
    if not silent:
        cp = packet(values, nonce, True)
        data[8192:8192+len(cp)] = cp
    return data


def screen():
    def chunk(tag, payload):
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag+payload))
    header = struct.pack(">2I5B", 720, 240, 8, 0, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(bytes(721*240))) + chunk(b"IEND", b""))


def fixture(path, number):
    path.mkdir()
    silent = number >= 3
    name = images.NAMES[int(silent)]
    nonce = f"{NONCE+number:016x}"
    rom = images.IMAGES[name]
    host = "1"*64
    m = dict(schema=1, wire_version=1, domain="console", profile=name, nonce=nonce,
             reset="warm", memory_bytes=8 << 20, i_boot="I_boot:ipl3_warm_8mb",
             controller_inputs="none", commit="d"*40, diff_sha256="c"*64,
             fail_fast=False, wait_seconds=0, input_sha256=digest(probe.canonical([rom, nonce, 0x03f00fc0])),
             runner_sha256=host, sc64raw_sha256="f"*64, toolchain="fixture", rom_sha256=rom,
             boot_path="SC64 direct ROM / libdragon CIC6102", cases=images.cases())
    st = dict(nonce=nonce, boot_mode="warm", toolchain="fixture", staged=True,
              nonce_offset=0x03f00fc0, info_confirmed=True, nonce_verified=True, rom_write_cfg1=4,
              cleared_slots=q.SLOTS, sc64_info="Boot mode: ROM (direct)\nROM write: Enabled")
    data = window(silent, NONCE+number)
    files = {"window-a.bin": data, "window-b.bin": data, "screen.png": screen()}
    cap = dict(frame_dimensions="720x240", verdict="pass", offline_replay_rejected=True, exit_code=0,
               sha256={key: digest(blob) for key, blob in files.items()})
    report = dict(capture=cap, early_stop=False, wire_version=1, total=98, verdict="pass",
                  exit_code=0, domain="console", nonce=nonce, runner_sha256=host, toolchain="fixture",
                  provisional_count=0 if silent else 50, expected_cases=98, discovery_count=98,
                  mismatch_count=0, expected_pass_count=0)
    for filename, blob in files.items():
        (path / filename).write_bytes(blob)
    for filename, obj in zip(("manifest", "stage", "run_report"), (m, st, report), strict=True):
        (path / (filename + ".json")).write_bytes(probe.canonical(obj))
    return m, st, report


class QualificationTest(unittest.TestCase):
    def test_link_and_package_guards(self):
        # Portable fixture for the physical envelope. The existing link test
        # separately checks real compiled kernels on every compiler version.
        for name in images.NAMES:
            silent = name.endswith("-silent")
            payload = bytearray(images.PAYLOADS[name][0])
            payload[0x290:0x290+len(images.code.KERNEL)] = images.code.KERNEL
            call = 0x4bbc if silent else 0x568c
            struct.pack_into(">2I", payload, call-0x400, 0x0c0001a4, 0x27a40018)
            if silent:
                struct.pack_into(">2I", payload, 0x49f8-0x400, 0x03e00008, 0)
            else:
                struct.pack_into(">7I", payload, 0x4a30-0x400, 0x8c820014, 0x14400003,
                                 0, 0x03e00008, 0, 0x080010b6, 0x24050001)
            rom = bytearray(0x101000)
            rom[:4] = b"\x80\x37\x12\x40"
            rom[8:12] = struct.pack(">I", 0x80000400)
            rom[0x1900:0x1960+len(payload)] = images.boot.build_minimal_elf32(payload)
            with self.assertRaisesRegex(ValueError, "libdragon"):
                images.check_image(name, rom)
            with self.assertRaisesRegex(ValueError, "payload changed"):
                images.check_payload(name, payload)
            with patch.object(images, "STAGE1", digest(bytes(4032))), \
                    patch.object(images, "STAGE2", digest(bytes(2304))), \
                    patch.dict(images.PAYLOADS, {name: (len(payload), digest(payload))}), \
                    patch.dict(images.IMAGES, {name: digest(rom)}):
                images.check_image(name, rom)
                for offset in (0, 64, 4096, 0x1908, 0x1960, 0x1960+0x290, 0x1960+0xd0c, -1):
                    changed = bytearray(rom)
                    changed[offset] ^= 1
                    with self.assertRaises(ValueError):
                        images.check_image(name, changed)
                for addr in (call+4, 0x49fc if silent else 0x4a48):
                    changed = bytearray(payload)
                    changed[addr-0x400] ^= 1
                    with self.assertRaisesRegex(ValueError, "delay slot|checkpoint driver"):
                        images.check_payload(name, changed)

    def test_windows_and_checkpoints(self):
        for silent in (False, True):
            a = window(silent)
            self.assertEqual(q.windows(a, a, NONCE, silent)["invalid_trials"], 0)
            for b, nonce, observer in ((a, NONCE+1, silent), (a, NONCE, not silent),
                                        (a[:-4], NONCE, silent), (a, NONCE, None)):
                with self.assertRaises(ValueError):
                    q.windows(a, b, nonce, observer)
            for offset in (8192, 8200, 16384, 16396, 3975):
                changed = a.copy()
                changed[offset] ^= 1
                with self.assertRaises(ValueError):
                    q.windows(changed, changed, NONCE, silent)
        a = window()
        values = control_words()
        values[2881, 1] ^= 1 << 16
        changed = packet(values, NONCE, True)
        a[8192:8192+len(changed)] = changed
        with self.assertRaisesRegex(ValueError, "prefix"):
            q.windows(a, a, NONCE, False)

    def test_resealed_wrong_words(self):
        # Mutations survive CRC to exercise the independent header and row checks.
        for off in (0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40, 44, 48, 52, 56, 60, 64, 68,
                    72, 76, 80, 84, 112, 3968):
            a = window(True)
            a[off+3] ^= 1
            struct.pack_into(">I", a, 3972, zlib.crc32(a[:3972]))
            with self.assertRaises(ValueError):
                q.windows(a, a, NONCE, True)
        for mask in (512, 256, 64, 1, 8 << 16):
            values = control_words()
            values[2880, 0] ^= mask
            a = window(True, values=values)
            with self.assertRaisesRegex(ValueError, "failed control"):
                q.windows(a, a, NONCE, True)
        self.assertNotIn(probe.GROUP, probe.run.PLATFORM)

    def test_staging_and_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = fixture(Path(tmp)/"fixture", 0)
            used = set()
            q.identity(*data, 0, used)
            with self.assertRaises(ValueError):
                q.identity(*data, 0, used)
            for index, key, value in (
                    (0, "nonce", "0"*16), (0, "cases", []), (0, "commit", ""), (0, "reset", "cold"),
                    (0, "wait_seconds", -1), (0, "wire_version", True), (2, "mismatch_count", False),
                    (0, "memory_bytes", 4 << 20), (0, "controller_inputs", "present"),
                    (0, "input_sha256", "9"*64), (0, "rom_sha256", probe.ROM_SHA256[0]),
                    (1, "nonce_offset", 0), (1, "staged", False), (1, "cleared_slots", []),
                    (1, "rom_write_cfg1", 0), (1, "sc64_info", data[1]["sc64_info"]+"\nROM write: Disabled"),
                    (2, "provisional_count", 0), (2, "discovery_count", 97), (2, "early_stop", True),
                    (2, "toolchain", "different"), (2, "verdict", "mismatch")):
                changed = deepcopy(data)
                changed[index][key] = value
                with self.assertRaises(ValueError):
                    q.identity(*changed, 0, set())

    def test_six_resets(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(images, "load", return_value=[]):
            paths = [Path(tmp)/str(i) for i in range(6)]
            for i, path in enumerate(paths):
                fixture(path, i)
            result = q.audit(None, paths)
            self.assertFalse(result["compatible"])
            self.assertEqual(len(result["runs"]), 6)
            self.assertTrue(all(not any(d.values()) for d in result["drift"].values()))
            for wrong in (paths[:5], paths[::-1], [paths[0], *paths[:2], *paths[3:]]):
                with self.assertRaises(ValueError):
                    q.audit(None, wrong)
            (paths[0]/"screen.png").write_bytes(screen()[:-1])
            with self.assertRaisesRegex(ValueError, "changed window"):
                q.audit(None, paths)
            for png, dims in ((screen()[:-1], "720x240"), (screen(), "720x480")):
                with self.assertRaises(ValueError):
                    q.check_screen(png, dims)

    def test_frozen_intervals(self):
        fixed = predictions.frozen()
        self.assertEqual(digest(probe.canonical(fixed)), predictions.FROZEN_SHA256)
        for group in fixed.values():
            a, b = (group[k]["interaction"] for k in probe.KINDS)
            separated = [i for i, (x, y) in enumerate(zip(a, b, strict=True))
                         if x[1] < y[0] or y[1] < x[0]]
            self.assertEqual(separated, predictions.PRIMARY)
        self.assertEqual(predictions.baseline()["normal"]["overlap"]["read"][1], [9, 9])
        self.assertEqual(fixed["normal"]["overlap"]["read"][1], [1, 1])
        row = predictions.decode(list(control_words().values()))
        bounds = predictions.bounds([row])
        row["contrasts"][5]["interaction"] += 1
        row["contrasts"][29]["interaction"] += 1
        row["trials"][33]["count"] += 1
        row["trials"][33]["ip2"] ^= 1
        failures = predictions.compare(row, bounds)
        self.assertEqual(failures["unresolved_primary"], [5])
        self.assertEqual(failures["unresolved_trials"], 1)
        self.assertEqual(failures["unresolved_contrasts"], 2)

    def test_private_replay_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            old = predictions.reference()
            for j, (k, runs) in enumerate(old.items()):
                for i, row in enumerate(runs):
                    n = f"{NONCE+6*j+i:016x}"
                    (folder/f"{k}-{i}.pre.json").write_bytes(probe.canonical(predictions.plan(k, i, n)))
                    row.update(rom_sha256=images.IMAGES[images.NAMES[i%2]], nonce_sha256=digest(bytes.fromhex(n)))
                    (folder/f"{k}-{i}.result.json").write_bytes(probe.canonical(row))
            seen = set()
            summary, _ = predictions.verify(folder, seen)
            self.assertEqual(len(seen), 12)
            self.assertEqual(summary["comparisons"]["overlap"][0]["unresolved_trials"], 24)
            with self.assertRaises(ValueError):
                predictions.verify(folder, seen)
            path = folder/"wait_first-5.result.json"
            row = probe.read_report(path)
            for key, value in (("phase", 0), ("silent", 1), ("steps", 0), ("runner_sha256", "0"*64),
                               ("nonce_sha256", "0"*64), ("aux", [1]*98)):
                path.write_bytes(probe.canonical({**row, key: value}))
                with self.assertRaises(ValueError):
                    predictions.verify(folder)


if __name__ == "__main__":
    unittest.main()
