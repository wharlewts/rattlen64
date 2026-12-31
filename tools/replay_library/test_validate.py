from contextlib import redirect_stdout
from io import BytesIO, StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

import validate as v


class LibraryTests(unittest.TestCase):
    def test_revision_and_ambiguity(self):
        movie = bytearray(1024)
        movie[:8] = b"M64\x1a\x03\0\0\0"
        movie[21] = movie[24] = movie[32] = 1
        movie[228:234] = bytes.fromhex("123456784502")
        payload, meta = v.m64(movie + b"1234tail")
        self.assertEqual(payload, b"1234")
        self.assertEqual(meta["ports"], [1])
        roms = {"old": {"crc1_country_revision": "123456784501"}}
        self.assertEqual(v.identify(meta, roms), (None, "blocked"))
        roms["new"] = {"crc1_country_revision": "123456784502"}
        self.assertEqual(v.identify(meta, roms), ("new", "unrun"))
        roms["other"] = roms["new"]
        self.assertEqual(v.identify(meta, roms), (None, "blocked"))
        movie[4] = 2
        _, legacy = v.m64(movie)
        self.assertEqual(v.identify(legacy, roms), (None, "blocked"))

    def test_short_or_inconsistent_m64(self):
        movie = bytearray(1024)
        movie[:8] = b"M64\x1a\x03\0\0\0"
        movie[21] = movie[24] = movie[32] = 1
        with self.assertRaisesRegex(ValueError, "truncated"):
            v.m64(movie + b"123")
        movie[32] = 3
        with self.assertRaisesRegex(ValueError, "controller"):
            v.m64(movie + b"1234")

    def test_bk2(self):
        image = BytesIO()
        with ZipFile(image, "w") as z:
            z.writestr("Header.txt", "SHA1 " + "AB" * 20 + "\r\n")
            z.writestr("Input Log.txt", "LogKey:#Reset|Power|#P1 B|#P3 A|\n|..|.|.|\n")
            z.writestr("MovieSaveRam.bin.zst", b"")
        _, meta = v.bk2(image.getvalue())
        self.assertEqual(meta["ports"], [1, 3])
        self.assertTrue(meta["state_member"])
        self.assertEqual(v.identify(meta, {"cart": {"sha1": "ab"*20}}), ("cart", "unrun"))

    def test_bk2_without_cartridge_id(self):
        log = b"LogKey:#Reset|Power|#P1 A|\n|..|.|\n"

        def movie(header):
            image = BytesIO()
            with ZipFile(image, "w") as z:
                z.writestr("Header.txt", "Platform N64\n" + header)
                z.writestr("Input Log.txt", log)
            return image.getvalue()

        valid = "SHA1 " + "12" * 20 + "\n"
        stream, meta = v.bk2(movie(""))
        self.assertEqual(stream, log)
        self.assertEqual(meta["ports"], [1])
        self.assertEqual(meta["frames"], 1)
        self.assertEqual(v.identify(meta, {"cart": {"sha1": "12"*20}}), (None, "blocked"))
        for bad in ("SHA1 short", "SHA1", valid * 2, valid + "SHA1 bad", " SHA1 invalid"):
            with self.subTest(header=bad), self.assertRaises(ValueError):
                v.bk2(movie(bad))

    def test_repeated_or_relabeled_stream(self):
        row = dict(id="one", format="pad", path="consoles/n64/pad/one.pad")
        with self.assertRaises(ValueError):
            v.manifest((json.dumps(row) + "\n") * 2)
        with self.assertRaises(ValueError):
            v.manifest(json.dumps(dict(row, format="n64r")))

    def test_missing_or_wrong_receipt(self):
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            path = Path(tmp) / "candidate.json"
            receipt = dict(source_sha256="1"*64, streams={"a": {"playback": "blocked"}})
            v.emit(receipt, path, False)
            original = path.read_bytes()
            for change in (dict(source_sha256="2"*64), dict(streams={})):
                path.write_text(json.dumps(dict(receipt, **change), sort_keys=True, indent=2) + "\n")
                with self.assertRaisesRegex(ValueError, "mismatched"):
                    v.emit(receipt, path, True)
            path.write_bytes(original)
            v.emit(receipt, path, True)


if __name__ == "__main__":
    unittest.main()
