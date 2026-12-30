"""Transport, oracle and documentation controls using synthetic words."""
import struct
import unittest
from unittest.mock import MagicMock, patch
import zlib

import ai
from audit_pair import audit, compare_repeats, summarize, verify_frame, verify_identity
from check_ai import KERNEL, check_image
from physical import cases, check_capture, CHECKS
from run import CHECKPOINTS, EXPECTED, GROUPS, PLATFORM, decode, decode_block
from hashlib import sha256


def block(n=11, checkpoint=False, reset=1, changed=None):
    rows = [[seq, cid, i, 0, word, word, 0, 0, 42]
            for seq, ((cid, i), word) in enumerate(ai.EXPECTED.items(), 1)]
    if changed is not None:
        rows[changed][4] ^= 1
        rows[changed][5] ^= 1
    payload = struct.pack(">3IQ7I", 0x4e363450, 1, 56+n*40, 42, reset,
                          8 << 20, n, 0, n+1, int(checkpoint), 0)
    payload += b"".join(struct.pack(">8IQ", *r) for r in rows[:n]) + b"END!"
    return payload + struct.pack(">I", zlib.crc32(payload))


def lines(prefix, data):
    return b"".join(prefix + data[i:i+32].hex().encode() + b"\n" for i in range(0, len(data), 32))


class PlatformTests(unittest.TestCase):
    def test_coverage(self):
        ids = set()
        for group in PLATFORM:
            first, start, counts = GROUPS[group]
            order = [first, *range(start, start + len(counts) - 1)]
            self.assertTrue(ids.isdisjoint(order))
            ids.update(order)
            self.assertTrue(0 < sum(counts) <= 128)
            self.assertEqual([(r["id"], r["index"]) for r in cases(group)],
                             [(cid, i) for cid, n in zip(order, counts) for i in range(n)])
            self.assertEqual(CHECKPOINTS[group], tuple(sorted(set(CHECKPOINTS[group]))))
            self.assertLess(max(CHECKPOINTS[group]), sum(counts))
        self.assertEqual(set(CHECKS), set(PLATFORM))
        self.assertEqual(sum(sum(GROUPS[g][2]) for g in PLATFORM), 5088)

    def test_audio_documented_bits_and_wrong_guest(self):
        rows = decode_block("next_ai", 42, block(), 1)
        self.assertEqual([r[5] for r in rows], [0, 0, 0, 1 << 30, 1 << 30,
                         0xc0000001, 0, 0, 4, 0, 0])
        for i in range(11):
            with self.assertRaises(ValueError):
                decode_block("next_ai", 42, block(changed=i), 1)

    def test_audio_every_word(self):
        symbols = f"80000400 <probe_ai>:\n{0x80000400+len(KERNEL):08x} <probe_ai_end>:\n"
        image = bytearray(4096) + KERNEL
        self.assertEqual(check_image(symbols, image), 0x80000400)
        for offset in range(4096, len(image), 4):
            image[offset] ^= 1
            with self.assertRaises(ValueError):
                check_image(symbols, image)
            image[offset] ^= 1

    def test_exact_checkpoints(self):
        primer = b"RATTLEN64_WARM_PRIMER steps=400\n"
        final = lines(b"N64P ", block()) + b"NEMU64_DONE reason=emux_exit steps=400 end\n"
        checkpoint = lines(b"N64C ", block(7, True))
        self.assertEqual(decode("next_ai", 42, primer + checkpoint + final, True, False),
                         decode("next_ai", 42, primer + final, True, True))
        for prefix in (b"", checkpoint * 2, lines(b"N64C ", block(6, True)),
                       lines(b"N64C ", block(7, True, changed=1))):
            with self.assertRaises(ValueError):
                decode("next_ai", 42, primer + prefix + final, True, False)
        for raw in (primer + checkpoint + final, primer + primer + final, final, primer + final[:-60]):
            with self.assertRaises(ValueError):
                decode("next_ai", 42, raw, True, True)

    def test_mixed_capture_sources(self):
        bundle = MagicMock()
        (bundle / "next_ai.z64").read_bytes.return_value = b"test"
        info = {"profiles": {"next_ai": {}}}
        captures = [MagicMock() for _ in range(6)]
        for changed in [("different", "diff"), ("commit", "different")]:
            replay = [([], "720x480", ("commit", "diff")), ([], "720x480", changed)]
            with patch("audit_pair.read", return_value=info), patch("audit_pair.validate_rom"), \
                    patch("audit_pair.check_one", side_effect=replay):
                with self.assertRaisesRegex(ValueError, "mixed capture sources"):
                    audit(bundle, "next_ai", "warm", captures, set())

    def test_repeat_drift_is_never_pooled(self):
        samples = [[(1, 1345, 6, 0, 0, 0, v, 0x201)] for v in [0x201]*3 + [0x601]*3]
        with self.assertRaisesRegex(ValueError, "drift"):
            compare_repeats(samples, True, False)
        result = compare_repeats(samples, True, True)
        self.assertTrue(result["drift"])
        self.assertNotIn("digest", result)
        self.assertEqual(result["varying"][0]["values"], [0x201]*3 + [0x601]*3)
        self.assertEqual([len(r["differences"]) for r in result["runs"]], [0]*3 + [1]*3)
        self.assertEqual(compare_repeats([samples[0]]*6, True, True), summarize(samples[0], True))

    def test_frame_dimensions(self):
        header = b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", 720, 480) + bytes(9)
        verify_frame(header, "720x480")
        for data, size in [(header, "720x240"), (header[:16], "720x480")]:
            with self.assertRaises(ValueError):
                verify_frame(data, size)

    def test_staging_identity(self):
        nonce = "000000000000002a"
        manifest = dict(nonce=nonce, commit="a"*40, diff_sha256="b"*64, reset="warm",
                        profile="next_ai", i_boot="I_boot:ipl3_warm_8mb", cases=cases("next_ai"))
        stage = dict(nonce=nonce, boot_mode="warm", nonce_verified=True, info_confirmed=True,
                     staged=True, rom_write_cfg1=4, nonce_offset=0x03f00fc0)
        report = dict(nonce=nonce, verdict="pass", early_stop=False, domain="console", total=11,
                      capture=dict(offline_replay_rejected=True, frame_dimensions="720x480"))
        used = set()
        verify_identity(manifest, stage, report, "next_ai", "warm", used)
        for m, s, seen in [(manifest, stage, used), (dict(manifest, commit=""), stage, set()),
                           (manifest, dict(stage, nonce_verified=False), set()),
                           (manifest, dict(stage, boot_mode="cold"), set())]:
            with self.assertRaises(ValueError):
                verify_identity(m, s, report, "next_ai", "warm", seen)

    def test_readback(self):
        m = dict(profile="next_ai", reset="warm", nonce="000000000000002a", domain="console",
                 memory_bytes=8 << 20, controller_inputs="none", cases=cases("next_ai"),
                 rom_sha256=sha256(b"test").hexdigest())
        a = block().ljust(24576, b"\0")
        self.assertEqual(len(check_capture("next_ai", m, b"test", a, a)), 11)
        for alt, b in [(m, a[:-1]), (m, a[:-1]+b"x"), (dict(m, reset="cold"), a),
                       (dict(m, nonce="1"), a), (dict(m, cases=[]), a)]:
            with self.assertRaises(ValueError):
                check_capture("next_ai", alt, b"test", a, b)

    def test_discovery_is_not_agreement(self):
        row = (1, 1037, 2, 0, 0, 0, 0x400, EXPECTED[1037, 2])
        result = summarize([row], True)
        self.assertEqual(result["differences"], [dict(id=1037, index=2, model=0, hardware=0x400)])
