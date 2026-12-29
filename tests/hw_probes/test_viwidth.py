"""Independent machine-code, eligibility, drift and packet mutations."""
import json
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

from audit_pair import digest
import check_viwidth as check
from viwidth_study import capture
from viwidth import WIDTH, SCALE, contrast, decode_words, summarize
from viwidth_transport import cases, decode_log, packet


def sample(study, delta=2000, extra=0, default=False):
    words = study.header
    for i in range(1, 17):
        cpu = 2 if i <= 8 else 3
        screen = 2 if i <= 4 or 9 <= i <= 12 else 3
        miss = i in (3, 4, 5, 6, 11, 12, 13, 14)
        reduced = i in (2, 4, 5, 7, 10, 12, 13, 15)
        end = 170 if miss else 110
        phases = 0x20e << 20 | end << 10 | 80
        geom = study.reduced if reduced else study.full
        diff = 1500 + (0 if reduced else delta) if cpu == screen else 0
        total = (85000 + extra + diff) if miss else 18432
        counters = [32768, 2048, 3] if default else [total, 1024, 0]
        words += [screen << 20, phases, geom, *counters, 0]
    return words + [0]*6


def block(study, words, ck=False, detail=0):
    count = 66 if ck else 128
    data = struct.pack(">3IQ7I", 0x4e363450, 1, 56+40*count, 7, 1, 8 << 20,
                       count, 0, count+1, int(ck), 0)
    for n, (cid, idx) in enumerate(study.keys[:count]):
        data += struct.pack(">8IQ", n+1, cid, idx, 0, 0, 0, words[n], detail, 7)
    data += b"END!"
    return data + struct.pack(">I", zlib.crc32(data))


def lines(prefix, blob):
    return b"".join(prefix + blob[i:i+32].hex().encode()+b"\n" for i in range(0, len(blob), 32))


class GeometryTests(unittest.TestCase):
    def test_linked_words_and_scope(self):
        labels = "800006a0 <probe_viwidth>:\n80000a80 <viwidth_loop>:\n80000d64 <probe_viwidth_end>:\n"
        self.assertTrue(set(WIDTH.keys).isdisjoint(SCALE.keys))
        for study, other, reg in ((WIDTH, SCALE, 36), (SCALE, WIDTH, 48)):
            kernel = check.kernel(study.name)
            self.assertEqual(len(kernel), 433*4)
            self.assertEqual(kernel[0x3e0:0x490], check.INTERVAL)
            writes = [w & 65535 for (w,) in struct.iter_unpack(">I", kernel)
                      if w >> 26 == 43 and w >> 21 & 31 == 16]
            self.assertEqual(writes, [4, reg, reg, 4])
            image = bytearray(0x12a0) + kernel
            self.assertEqual(check.check_image(study.name, labels, image), check.BASE)
            with self.assertRaises(ValueError):
                check.check_image(other.name, labels, image)
            with self.assertRaises(ValueError):
                check.check_image(study.name, labels.replace("a80", "a84"), image)
            for i in range(0x12a0, len(image), 4):
                image[i+3] ^= 1
                with self.subTest(pos=i, name=study.name), self.assertRaises(ValueError):
                    check.check_image(study.name, labels, image)
                image[i+3] ^= 1

    def test_eligibility(self):
        for study in (WIDTH, SCALE):
            original = sample(study)
            self.assertFalse(decode_words(study, original, "hardware")["failures"])
            self.assertFalse(decode_words(study, sample(study, default=True), "default")["failures"])
            self.assertTrue(decode_words(study, original, "default")["failures"])
            changes = [(i, 1) for i in (*range(10), *range(122,128))]
            for i in range(10, 122, 7):
                for j, bit in ((0, 1<<20), (1, 2), (1, 1<<10), (1, 1<<19),
                               (1, 1<<21), (2, 1), (3, 1<<23), (4, 4096), (5, 1), (6, 1)):
                    changes.append((i+j, bit))
            changes.extend([(14, 1), (25, (170 ^ 110) << 10)])
            for i, bit in changes:
                words = original.copy()
                words[i] ^= bit
                with self.subTest(study=study.name, pos=i, bit=bit):
                    item = decode_words(study, words, "pipeline")
                    self.assertTrue(item["failures"])
                    self.assertEqual(contrast(study, [item])[1]["full"]["verdict"], "invalid controls")

    def test_observers(self):
        for study in (WIDTH, SCALE):
            rows = [decode_words(study, sample(study, extra=x), "hardware") for x in (-10,0,10)*2]
            report = summarize(study, rows)
            self.assertEqual(report["outcome"], "prediction supported")
            self.assertEqual(len(report["varying"]), 8)
            for cpu, offsets in enumerate(((3,6,4,5), (14,11,13,12))):
                row = report["normal"][cpu]
                self.assertEqual(row["cases"], [study.base+x for x in offsets])
                self.assertEqual(row["interaction"]["bounds"], [1960,2040])
                self.assertEqual(row["interaction"]["paired"], [2000]*3)
            rows[4] = decode_words(study, sample(study, extra=3000), "hardware")
            report = summarize(study, rows)
            self.assertEqual(report["outcome"], "unresolved")
            self.assertEqual(report["normal"][0]["interaction"]["verdict"], "positive")
            self.assertEqual(report["silent"][0]["interaction"]["verdict"], "unresolved")
            rows[5] = decode_words(study, sample(study, default=True), "hardware")
            self.assertEqual(summarize(study, rows)["outcome"], "invalid controls")

    def test_offline_capture(self):
        for study in (WIDTH, SCALE):
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp)
                nonce = "0000000000000007"
                image = digest(study.name.encode())
                manifest = dict(profile=study.group, cases=cases(study), nonce=nonce, domain="console",
                                reset="warm", i_boot="I_boot:ipl3_warm_8mb", memory_bytes=8 << 20,
                                controller_inputs="none", commit="a"*40, diff_sha256="b"*64,
                                rom_sha256=image)
                stage = dict(nonce=nonce, nonce_offset=0x03f00fc0, boot_mode="warm",
                             nonce_verified=True, info_confirmed=True, staged=True, rom_write_cfg1=4)
                window = block(study, sample(study)).ljust(24576, b"\0")
                screen = bytes.fromhex("89504e470d0a1a0a0000000d49484452") + struct.pack(">II", 720, 480) + bytes(9)
                blobs = {"window-a.bin": window, "window-b.bin": window, "screen.png": screen}
                for name, data in blobs.items():
                    (path / name).write_bytes(data)
                hashes = {name: digest(data) for name, data in blobs.items()}
                report = dict(nonce=nonce, domain="console", early_stop=False, verdict="pass", total=128,
                              capture=dict(offline_replay_rejected=True, frame_dimensions="720x480", sha256=hashes))
                for name, obj in (("stage", stage), ("manifest", manifest), ("run_report", report)):
                    (path / (name+".json")).write_text(json.dumps(obj))
                used = set()
                row, dimensions, identity = capture(study, path, study.group, image, used)
                self.assertEqual(row, decode_words(study, sample(study), "hardware"))
                self.assertEqual((dimensions, identity), ("720x480", ("a"*40,"b"*64)))
                with self.assertRaisesRegex(ValueError, "nonce"):
                    capture(study, path, study.group, image, used)
                with self.assertRaisesRegex(ValueError, "source"):
                    capture(study, path, study.group, "c"*64, set())
                (path / "window-b.bin").write_bytes(window[:-1]+b"1")
                with self.assertRaisesRegex(ValueError, "changed"):
                    capture(study, path, study.group, image, set())
                hashes["window-b.bin"] = digest(window[:-1]+b"1")
                (path / "run_report.json").write_text(json.dumps(report))
                with self.assertRaisesRegex(ValueError, "identical"):
                    capture(study, path, study.group, image, set())

    def test_transport(self):
        for study, other in ((WIDTH, SCALE), (SCALE, WIDTH)):
            words = sample(study)
            self.assertEqual(len(cases(study)), 128)
            body = block(study, words)
            self.assertEqual(packet(study, 7, 1, body), words)
            for args in ((other,7,1,body), (study,9,1,body), (study,7,0,body),
                         (study,7,1,body[:-1]), (study,7,1,block(study, words, detail=1))):
                with self.assertRaises(ValueError):
                    packet(*args)
            header = b"RATTLEN64_PIPELINE enabled\nRATTLEN64_WARM_PRIMER steps=500\n"
            footer = b"NEMU64_DONE reason=emux_exit steps=3000 end\n"
            prior = lines(b"N64C ", block(study, words, ck=True))
            final = lines(b"N64P ", body)
            normal = decode_log(study, header+prior+final+footer, 7, True, False, "pipeline")
            self.assertEqual(normal, decode_log(study, header+final+footer, 7, True, True, "pipeline"))
            changed = lines(b"N64C ", block(study, sample(study, extra=1), ck=True))
            for data in (final+prior, changed+final, final, prior+final+final):
                with self.assertRaises(ValueError):
                    decode_log(study, header+data+footer, 7, True, False, "pipeline")


if __name__ == "__main__":
    unittest.main()
