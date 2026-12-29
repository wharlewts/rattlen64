"""IP2 controls, mutation checks and preregistered predictions."""
import struct
import unittest

import check_cross
import check_edges
import check_phase
import check_predict
import cross
import edges
import ip2_predictions as hypotheses
import predict
from run import decode
from test_run import session

PAIRS = ((cross, check_cross), (edges, check_edges), (predict, check_predict))


def fixture(profile, changed=None):
    def replace(rows):
        rows[:] = [[seq, cid, index, 0, word, word, 0, 0, 42]
                   for seq, ((cid, index), word) in enumerate(profile.EXPECTED.items(), 1)]
        if changed is not None:
            rows[changed][4] ^= 0x400
            rows[changed][5] ^= 0x400
    return session(replace)


class IP2Predictions(unittest.TestCase):
    def test_every_word(self):
        for p, checker in PAIRS:
            symbol = f"probe_{p.__name__}"
            dis = f"80000690 <{symbol}>:\n{checker.END:08x} <{symbol}_end>:\n"
            image = bytearray(0x1290) + checker.KERNEL
            self.assertEqual(checker.check_image(dis, image), 0x80000690)
            for offset in range(0x1290, len(image), 4):
                image[offset] ^= 1
                with self.subTest(symbol=symbol, offset=offset), self.assertRaises(ValueError):
                    checker.check_image(dis, image)
                image[offset] ^= 1
            for bad in ("", dis * 2, dis.replace("0690", "06a0")):
                with self.assertRaises(ValueError):
                    checker.check_image(bad, image)

    def test_every_record(self):
        for p, _ in PAIRS:
            group = f"next_{p.__name__}"
            _, rows = decode(group, 42, fixture(p))
            self.assertEqual([r[5] for r in rows], list(p.EXPECTED.values()))
            for seq in range(len(rows)):
                with self.subTest(group=group, seq=seq), self.assertRaises(ValueError):
                    decode(group, 42, fixture(p, seq))

    def test_fixed_pc_and_gap(self):
        for p, checker in PAIRS:
            for cid in range(p.GROUP[1], p.GROUP[0]):
                store, sample = p.pcs(cid, 0)
                for i in range(p.GROUP[2][1]):
                    self.assertEqual(p.pcs(cid, i), (store, sample))
                start, end = store - checker.BASE, sample - checker.BASE
                self.assertEqual(struct.unpack_from(">I", checker.KERNEL, start)[0],
                                 0xAD8F000C if p is cross else 0xAC6E0000)
                self.assertEqual(checker.KERNEL[start+4:end], bytes(end-start-4))
                self.assertEqual(struct.unpack_from(">I", checker.KERNEL, end)[0], 0x40186800)
        self.assertEqual(check_cross.KERNEL[0x14c0-0x690:], check_phase.KERNEL[0x14c0-0x690:])

    def test_dispatch_controls(self):
        for p, checker in PAIRS:
            body = checker.KERNEL
            words = struct.unpack(f">{len(body)//4}I", body)
            fills = [w - 0xBCB40000 for w in words if w >> 16 == 0xBCB4]
            self.assertEqual(fills, list(range(0, 320, 32)))
            rows, pending = [], []
            for word in words:
                if word >> 16 == 0xBCB0:
                    pending.append(word & 0xffff)
                if word == 0x00A0F809:
                    rows.append(pending)
                    pending = []
            if p is cross:
                targets = [w & 0xffff for w in words if w >> 16 == 0x24AE]
                self.assertEqual(targets, [48, 44, 40, 48])
                self.assertEqual(rows, [[], [64], [96], [128], [64, 96, 128]] * 4)
            else:
                self.assertEqual(rows, [[], [96]] * len(p.ACTIONS))

    def test_h1_tables(self):
        def bits(group, cid, indices):
            return "".join(str((hypotheses.predict_word(group, cid, i) >> 10) & 1)
                           for i in indices)
        for cid, expected in enumerate(("11111", "11010", "11111", "11100", "11010", "11100"), 1400):
            self.assertEqual(bits("next_cross", cid, range(20)), expected * 4)
        for group, start, old, new, even, odd in (
                ("next_edges", 1410, "1010010100", "0101010100", 4, 2),
                ("next_predict", 1420, "10101001", "01010101", 5, 1)):
            for trial in range(6):
                for parity, change in enumerate((even, odd)):
                    indices = range(parity, 2 * len(old), 2)
                    self.assertEqual(bits(group, start + trial, indices), old if trial < change else new)

    def test_context_and_selection(self):
        for group, p in hypotheses.PROFILES.items():
            words = p.EXPECTED.copy()
            for row in hypotheses.rows(group, p.EXPECTED):
                words[row["case"], row["index"]] = row["h1"]
            self.assertEqual(hypotheses.score(group, words)["h1_errors"], 0)
            key = row["case"], row["index"]
            words[key] ^= 1
            self.assertEqual(hypotheses.score(group, words)["context_errors"], 1)
            words.pop(key)
            with self.assertRaises(ValueError):
                hypotheses.score(group, words)
            with self.assertRaises(ValueError):
                hypotheses.predict_word(group, p.GROUP[0], 0)

    def test_prior_exceptions_stay_visible(self):
        import json
        from test_evidence import DATA, digest
        first = json.loads((DATA / "platform-warm.json").read_text())
        second = json.loads((DATA / "platform-followup.json").read_text())
        scores = {}
        for p in first["profiles"] + second["initial"]["profiles"]:
            group = p["group"]
            if group not in hypotheses.PROFILES:
                continue
            words = hypotheses.PROFILES[group].EXPECTED.copy()
            for diff in p["differences"]:
                if isinstance(diff, dict):
                    cid, i, before, observed = (diff[k] for k in ("id", "index", "model", "hardware"))
                else:
                    cid, i, before, observed = diff
                self.assertEqual(words[cid, i], before)
                words[cid, i] = observed
            self.assertEqual(digest(words), p["digest"])
            result = hypotheses.score(group, words)
            scores[group] = (result["h0_errors"], result["h1_errors"])
        self.assertEqual(scores, {"next_sp": (1, 0), "next_ip": (4, 0),
                                  "next_gap": (42, 0), "next_fine": (33, 2)})
        for run in second["placement"]["profile"]["runs"]:
            words = hypotheses.phase.EXPECTED.copy()
            for cid, bits in enumerate(run["ip2_by_case"], 1340):
                for i, bit in enumerate(bits):
                    words[cid, i] |= int(bit) << 10
            self.assertEqual(digest(words), run["digest"])
            self.assertEqual(hypotheses.score("next_phase", words),
                             dict(trials=60, h0_errors=39, h1_errors=9, context_errors=0))
