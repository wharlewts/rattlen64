"""Synthetic checks for the FPGA transcript reader and prediction split."""
import itertools
import unittest

from rtl_rsp import OPS, expected, observed, resumed


class VectorProbe(unittest.TestCase):
    def test_discriminating_cases(self):
        differences = 0
        for op, dest, gap in itertools.product(OPS, (1, 2, 3), range(5)):
            now = expected(op, dest, gap, False)
            prior = expected(op, dest, gap, True)
            if now != prior:
                differences += 1
                self.assertEqual([k for k in now if now[k] != prior[k]], [12])
                self.assertIn(op, (0x1C, 0x1E, 0x1F))
                self.assertIn(gap, (0, 1))
                self.assertEqual(prior[12][:4], "0009" if gap == 0 else "000C")
        self.assertEqual(differences, 18)  # repeated with two VMUDM positions

    def test_alias_and_preservation(self):
        for dest in (1, 2, 3):
            row = expected(0x3E, dest, 0, False)
            self.assertEqual(row[dest], "0000"*8)
            self.assertEqual(row[12], "002400260028002A002C002E00300032")
            null = expected(0x3F, dest, 0, False)
            self.assertEqual(null[12], "AFFD"*8)
            self.assertNotEqual(null[dest], row[dest])

    def test_store_log(self):
        regs = expected(28, 3, 0, False)
        rows = [f"sim: STORE {k:02X} FFFF {v}" for k, v in regs.items()]
        log = "\n".join(rows + ["sim: HALT"])
        self.assertEqual(observed(log), regs)
        for bad in (log.replace("FFFF ", "FFFE ", 1), log + "\n" + rows[0],
                    "\n".join(rows), log + "\nsim: HALT", log.split("\n", 1)[1],
                    log.replace("0024", "00XX"), rows[0] + "\n" + log):
            with self.assertRaises(ValueError):
                observed(bad)

    def test_restart_requires_preserved_inputs(self):
        regs = resumed(0x3F)
        self.assertEqual(regs[3][:4], "0004")
        self.assertEqual(regs[12], "0009"*8)
        self.assertEqual(resumed(0x3D)[12][:4], "0024")
        lines = [f"sim: STORE {k:02X} FFFF {v}" for k, v in regs.items()]
        lines.insert(2, "sim: PAUSE")
        log = "\n".join(lines + ["sim: HALT"])
        self.assertEqual(observed(log, restart=True), regs)
        for bad in (log.replace("PAUSE", ""), log.replace("0009", "0000", 1),
                    log.replace("PAUSE", "PAUSE\nsim: PAUSE")):
            with self.assertRaises(ValueError):
                observed(bad, restart=True)
