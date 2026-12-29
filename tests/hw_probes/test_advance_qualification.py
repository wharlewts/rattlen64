"""Fail-closed checks for serialized SI packaging, execution and transport."""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zlib

import advance
import advance_qualification as q
import advance_qualification_images as images
from check_advance import BASE, KERNEL, PAIR
from advance_qualification_negative import poisoned
from test_advance import MI, SI, NONCE, Script


def packet(words, nonce=NONCE):
    block = struct.pack(">3IQ7I", 0x4e363450, 1, 3016, nonce, 1, 8 << 20, 74, 0, 75, 0, 0)
    for seq, (key, word) in enumerate(zip(advance.KEYS, words, strict=True), 1):
        block += struct.pack(">8IQ", seq, *key, 0, 0, 0, word, 0, nonce)
    block += b"END!"
    return block + struct.pack(">I", zlib.crc32(block))


def log(data):
    rows = [b"N64P "+data[i:i+32].hex().encode() for i in range(0, len(data), 32)]
    return b"\n".join([b"RATTLEN64_PIPELINE enabled", b"RATTLEN64_WARM_PRIMER steps=90", *rows,
                       b"NEMU64_DONE reason=emux_exit steps=100 final_pc=0xFFFFFFFF80000670 "
                       b"status=0x34000000 cause=0x30008000 epc=0xFFFFFFFFFFFFFFFF", b""])


class Fault(Script):
    """Inject a single fault at a selected trial with the earlier writes intact."""
    def __init__(self, trial, where):
        super().__init__()
        self.trial, self.where = trial, where
        self.source = 0xa0000000 | advance.BASES[trial-1]

    def read(self, addr):
        word = super().read(addr)
        if len(self.bases) == self.trial-1 and not self.pending:
            if self.where == "source-before" and addr == self.source+60:
                return word ^ 1
            if self.where == "address" and addr == SI and word == advance.BASES[self.trial-1]:
                return word ^ 8
        if len(self.bases) == self.trial:
            if self.pending:
                if self.where == "source-after" and addr == self.source+60:
                    return word ^ 1
                if self.where == "lower" and addr == self.source-4:
                    return word ^ 1
                if self.where == "upper" and addr == self.source+64:
                    return word ^ 1
                if self.where == "missing-irq" and addr == MI:
                    return 0
                if self.where == "wrong-completion" and addr == SI+24 and word == 4096:
                    return 4104
            elif self.where == "ack-si" and addr == SI+24:
                return 4096
            elif self.where == "ack-mi" and addr == MI:
                return 2
        return word


class QualificationTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("mips-linux-gnu-gcc"), "needs cross tools")
    def test_linked_payload_and_delay_slots(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = [Path(tmp)/(n+".bin") for n in PAIR]
            subprocess.run(["make", "-s", "OBSERVE=", "BUILD_DIR="+tmp, *paths],
                           cwd=images.HERE, check=True, timeout=120)
            for name, path in zip(PAIR, paths, strict=True):
                data = path.read_bytes()
                images.check_layout(name, data)
                offset = (0x2630 if name == PAIR[0] else 0x1b60) - 0x400
                for pos in (0x254, 0x258, BASE-0x80000400, BASE-0x80000400+len(KERNEL)-4,
                            offset+0x68, offset+0x70, offset+0x108, offset+0x110, offset+0x114,
                            offset+0x11c, offset+0x120):
                    changed = bytearray(data)
                    changed[pos] ^= 1
                    with self.assertRaises(ValueError):
                        images.check_layout(name, changed)
                # A valid layout alone is insufficient for physical qualification.
                altered = bytearray(data)
                altered[-1] ^= 1
                images.check_layout(name, altered)
                with self.assertRaisesRegex(ValueError, "wrong linked SI observer"):
                    images.check_payload(name, altered)
                with self.assertRaises(ValueError):
                    images.check_payload(name, data[:-1])
                with self.assertRaises(ValueError):
                    images.check_image(name, bytes(0x101000))

    def test_four_independent_gates(self):
        for n in range(1, 5):
            for where in ("address", "source-before", "source-after", "lower", "upper",
                          "missing-irq", "wrong-completion", "ack-si", "ack-mi"):
                dev = Fault(n, where)
                words = dev.run()
                with self.subTest(trial=n, phase=where):
                    count = n-int(where in ("address", "source-before"))
                    self.assertEqual(dev.bases, list(advance.BASES[:count]))
                    self.assertEqual(words[0], 0xdeadbeef)
                    self.assertEqual(words[3+n*17:], [0xdeadbeef]*(71-n*17))
                    with self.assertRaises(ValueError):
                        q.decode(log(packet(words)), NONCE)

    def test_poll_boundary(self):
        # Two early busy reads plus up to 16,384 further polls.
        last = Script(busy=16385)
        self.assertTrue(advance.diagnose(last.run())["valid"])
        self.assertEqual((last.bases, last.acks), (list(advance.BASES), 4))
        for busy, ack in ((16386, 1), (32769, 1), (32770, 0)):
            failed = Script(busy=busy)
            with self.assertRaises(ValueError):
                q.score(failed.run())
            self.assertEqual((len(failed.bases), failed.acks), (1, ack))

    def test_ambiguous_controls(self):
        words = Script().run()
        for start in (3, 20, 37, 54):
            for i in (0, 1, 2, 3, 5, 6, 7, 9, 10, 11, 13, 14):
                bad = words.copy()
                bad[start+i] ^= 8
                with self.assertRaises(ValueError):
                    q.score(bad)
            for a, b in ((4096, 1), (0, 1), (1, 2), (8, 4096), (1, 4104)):
                bad = words.copy()
                bad[start+3], bad[start+5] = a, b
                with self.assertRaises(ValueError):
                    q.score(bad)

    def test_completions(self):
        for delta, label in ((0, "base"), (56, "last_beat"), (64, "end")):
            words = Script(delta=delta).run()
            result = q.decode(log(packet(words)), NONCE)
            self.assertEqual(result["matches"], [label])
            self.assertEqual(result["differences"][label], dict.fromkeys(advance.PHASES, 0))
            words[3+8] |= 0x80000000
            words[54+15] += 4
            mixed = q.score(words)
            self.assertFalse(mixed["matches"])
            self.assertEqual(mixed["differences"][label], dict(complete=1, late=0, ack=1, delayed=0))

    def test_transport_headers(self):
        blob = packet(Script().run())
        for pos in (*range(0, 48, 4), *(48+i for i in (0, 4, 8, 12, 16, 20, 28, 32, 36)),
                    len(blob)-8):
            altered = bytearray(blob[:-4])
            altered[pos+3] ^= 1
            with self.assertRaises(ValueError):
                q.decode(log(altered+struct.pack(">I", zlib.crc32(altered))), NONCE)
        valid = log(blob)
        for bad in (valid+valid, valid.replace(b"steps=90", b"steps=0"), valid.replace(b"N64P ", b"N64C "),
                    valid.replace(b"steps=100", b"steps=50000001"), valid+b"unknown\n",
                    valid.replace(b"41445631", b"41445630"), valid.replace(b"N64P ", b"N64P   ", 1)):
            with self.assertRaises(ValueError):
                q.decode(bad, NONCE)
        for nonce in (NONCE ^ 1, 0, 1, 1 << 32, True):
            with self.assertRaises(ValueError):
                q.decode(valid, nonce)

    def test_dual_windows(self):
        window = packet(Script().run()).ljust(24576, b"\x00")
        self.assertEqual(q.windows(window, window, NONCE)["matches"], ["last_beat"])
        for pos in (0, 3015, 8192, 8192+47, 16384, 16384+47):
            bad = window[:pos]+b"\x01"+window[pos+1:]
            with self.assertRaises(ValueError):
                q.windows(window, bad, NONCE)
            with self.assertRaises(ValueError):
                q.windows(bad, bad, NONCE)
        with self.assertRaises(ValueError):
            q.windows(window[:-1], window[:-1], NONCE)

    def test_manifest_and_inputs(self):
        kind = next(iter(q.RUNNERS))
        pre = q.plan(kind, PAIR[0], f"{NONCE:016x}")
        seen = set()
        self.assertEqual(q.check_pre(pre, kind, PAIR[0], seen), NONCE)
        with self.assertRaises(ValueError):
            q.check_pre(pre, kind, PAIR[0], seen)
        for field, bad in (("reset","cold"), ("pipeline",1), ("runner_sha256","0"*64),
                           ("nonce","0"*16), ("nonce","0"*8+"f"*8), ("nonce","f"*8+"0"*8),
                           ("nonce",1), ("rom_sha256",q.IMAGES[PAIR[1]]), ("extra",0)):
            with self.assertRaises(ValueError):
                q.check_pre(pre | {field: bad}, kind, PAIR[0], set())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"bundle_manifest.json"
            path.write_text('{"schema":1,"schema":1}')
            with self.assertRaises(ValueError):
                images.load(path.parent)
            path.write_text(json.dumps(q.manifest() | {"schema": True}))
            with self.assertRaises(ValueError):
                images.load(path.parent)

    def test_negative_fixture(self):
        for challenge in (1, 1 << 32):
            bad = [0xdeadbeef]*74
            poisoned(log(packet(bad, challenge)), challenge)
            bad[-1] = 0
            with self.assertRaises(ValueError):
                poisoned(log(packet(bad, challenge)), challenge)
        with self.assertRaises(ValueError):
            poisoned(log(packet([0xdeadbeef]*74)), NONCE)

    def test_pinned_reference(self):
        archive = images.read(images.HERE.parents[1] / "docs/validation/advance-model.json")
        for name in PAIR:
            self.assertEqual(q.digest(q.canonical(archive[name]["words"])), q.REFERENCE)
            self.assertNotEqual(archive[name]["rom_sha256"], q.IMAGES[name])

    def test_prediction_stops_at_fault(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp)/"fake"
            fake.write_bytes(b"test")
            with patch.object(q, "load", return_value=dict.fromkeys(PAIR, b"")), \
                    patch.object(q, "RUNNERS", dict.fromkeys(q.RUNNERS, q.digest(b"test"))), \
                    patch.object(q, "replay", side_effect=lambda r, b, n: log(packet(Script(fault="mi").run(), n))) as replay:
                with self.assertRaisesRegex(ValueError, "failed SI control"):
                    q.predict(None, Path(tmp)/"fresh", [fake, fake])
                self.assertEqual(replay.call_count, 1)

    def test_reconstruction(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            nonce = NONCE
            for kind in q.RUNNERS:
                for name in PAIR:
                    path = out/(kind+"-"+name)
                    pre = q.plan(kind, name, f"{nonce:016x}")
                    path.with_suffix(".pre.json").write_bytes(q.canonical(pre))
                    path.with_suffix(".log").write_bytes(log(packet(Script(delta=0).run(), nonce)))
                    nonce += 1
            result = q.reconstruct(out)
            self.assertNotIn("nonce", q.canonical(result).decode())
            self.assertFalse(result["model_drift"])
            self.assertEqual(len(result["observations"]), 1)
            (out/"summary.json").write_bytes(q.canonical(result))
            self.assertEqual(q.verify(out), result)
            for key in ("scores", "profile", "words", "step"):
                edited = deepcopy(result)
                if key == "scores":
                    edited["scores"][q.REFERENCE]["matches"] = ["end"]
                elif key == "profile":
                    edited["external"] = "/private"
                elif key == "words":
                    edited["observations"][q.REFERENCE][11] += 8
                else:
                    edited["runs"]["overlap"][PAIR[0]]["steps"] = False
                with self.assertRaises(ValueError):
                    q.check_summary(edited)


if __name__ == "__main__":
    unittest.main()
