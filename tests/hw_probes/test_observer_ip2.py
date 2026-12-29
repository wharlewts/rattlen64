"""Linked instructions, archival reference identity and frozen observer decisions."""
from pathlib import Path
import tempfile
import unittest

import check_observer as checker
import observer_ip2 as study
from test_evidence import digest


def fixture(deltas, invalid=None):
    reference = study.reference()
    runs, outputs = [], {}
    for n, (step18, step19) in enumerate(deltas):
        silent = n in (1, 2, 5)
        prior = reference[silent, n//2 + 1]
        words = study.EXPECTED.copy()
        for key, value in prior.items():
            words[key[0]+200, key[1]] = value
        for gap, delta in ((18, step18), (19, step19)):
            candidates = [key for key, word in prior.items()
                          if study.original.trial(*key)[0] == gap and study.original.trial(*key)[1] >= 2
                          and (word == study.original.EXPECTED[key]) == (delta > 0)]
            if len(candidates) < abs(delta):
                raise ValueError("impossible synthetic count")
            for cid, index in candidates[:abs(delta)]:
                words[cid + 200, index] ^= 0x400
        if invalid and n == invalid[0]:
            words[invalid[1]] ^= invalid[2]
        key = digest(words)
        outputs[key] = [[cid, col, study.EXPECTED[cid, col], word]
                        for (cid, col), word in words.items() if study.EXPECTED[cid, col] != word]
        runs.append(dict(silent=silent, digest=key))
    return dict(domain="I_boot", reset="warm", memory_bytes=8 << 20, unique_nonces=6,
                blocks={"panel": dict(group=study.GROUP, runs=runs)}, outputs=outputs)


class ObserverTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(study.registered())

    def test_exact_exchange(self):
        baseline = checker.Checker(0).KERNEL
        changed = [checker.BASE + i for i in range(0, len(baseline), 4)
                   if baseline[i:i+4] != checker.KERNEL[i:i+4]]
        self.assertEqual(changed, [0x8000176C, 0x8000177C])
        dis = "80000690 <probe_observer>:\n800018e8 <probe_observer_end>:\n"
        image = bytearray(0x1290) + checker.KERNEL
        self.assertEqual(checker.check_image(dis, image), checker.BASE)
        for pos in range(0x1290, len(image), 4):
            image[pos] ^= 1
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                checker.check_image(dis, image)
            image[pos] ^= 1
        self.assertEqual(study.campaign.model(study.GROUP), study.EXPECTED)
        self.assertEqual(len(study.physical.cases(study.GROUP, True)), 121)

    def test_reference(self):
        counts = [list(study.observations(words, 140)["old"].values())
                  for words in study.reference().values()]
        self.assertEqual(counts, [[48, 3], [46, 0], [48, 1], [48, 3], [48, 1], [47, 0]])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "changed.json"
            path.write_bytes(study.REFERENCE.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                study.reference(path)

    def test_both_gaps_and_residuals(self):
        result = study.score(fixture([(-12, 12)] * 5 + [(-11, 12)]))
        self.assertEqual(result["advance"], {"18": -1, "19": 1})
        self.assertEqual(result["replicated"], {"18": False, "19": True})
        self.assertEqual(result["rows"][-1]["held_match"], {"18": False, "19": True})

    def test_no_held_selection(self):
        result = study.score(fixture([(-11, 12), (-12, 11)] + [(-24, 24)] * 4))
        self.assertTrue(result["diagnostic_only"])
        self.assertEqual(result["advance"], {})
        self.assertEqual(result["replicated"], {})
        self.assertEqual(result["rows"][-1]["delta"], {"18": -24, "19": 24})

    def test_controls_and_context(self):
        deltas = [(-12, 12)] * 6
        result = study.score(fixture(deltas, (1, (2700, 2), 0x400)))
        self.assertEqual(result["rows"][1]["control_failures"], [[2700, 2]])
        self.assertTrue(result["diagnostic_only"])
        result = study.score(fixture(deltas, (4, (2700, 4), 1)))
        self.assertEqual(result["rows"][4]["context_failures"], [[2700, 4]])
        self.assertEqual(result["replicated"], {"18": False, "19": False})

    def test_invalid_capture(self):
        with self.assertRaises(ValueError):
            study.score(fixture([(0, 0)] * 6, (4, (2712, 0), 1)))
        report = fixture([(0, 0)] * 6)
        report["blocks"]["panel"]["runs"][1]["silent"] = False
        with self.assertRaises(ValueError):
            study.score(report)
