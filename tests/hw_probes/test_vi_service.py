"""Keep MB116 phase, accounting and perturbation checks offline and paired."""
from copy import deepcopy
from hashlib import sha256
import unittest

import vi_service as service
import vi_phase as phase
import vi_phase_check as checks


class FillAccounting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = service.loads.read(service.ARCHIVE)
        cls.plan = service.loads.read(phase.FORECAST)
        cls.results = service.loads.read(checks.PANEL)

    def test_every_boundary(self):
        self.assertEqual(sha256(service.ARCHIVE.read_bytes()).hexdigest(),
                         "5072e8b3cb73a1ceda10d7a092f39bd8b41949d3ae6f0486f95ae5a6dd075c84")
        rows = service.check(self.base)
        self.assertEqual(len(rows),96)
        contrasts = service.contrasts(rows)
        for variant, expected in {
            "00-silent": [2115,747,90,156], "01-silent": [378,63,504,3],
            "10-silent": [1620,693,135,144], "11-silent": [378,99,477,-6],
            "00-normal": [171,-99,0,6], "01-normal": [0,0,0,-12],
            "10-normal": [-801,-297,0,-30], "11-normal": [0,0,18,-6],
        }.items():
            self.assertEqual(contrasts[variant], [expected]*3)

    def test_partial_exposure(self):
        # Stub plain 01 load 19 and ELF observer 11 load 36 see the same 63 clocks.
        for key,index in (("01-stub-plain",19),("11-elf-observer",36)):
            for trial in range(3):
                name = f"{key}-next_vipos240-silent-{trial}"
                seed = self.base["entries"][name][0]
                _,_,loads = service.replay(seed)
                self.assertEqual([(i+1,p) for i,p in enumerate(loads) if p[0]],
                                 [(index,(378,0,0,0))])

    def test_same_score_different_costs(self):
        for corner, expected in zip(service.loads.CORNERS, ((5,1),(3,19),(0,None),(115,7)), strict=True):
            name = corner+"-next_vipos240-silent-0"
            loads = [service.replay(self.base["entries"][k+"-"+name][0])[2] for k in ("01","11")]
            self.assertEqual(phase.difference(*loads),list(expected))

    def test_prespecified_interventions(self):
        self.assertEqual(sha256(checks.PANEL.read_bytes()).hexdigest(),
                         "544d226183a4884353ec7ed8f11c7fb9c367a4119be98f83cb092c682a4f2168")
        result = checks.score(self.results)
        self.assertEqual(result["observations"],160)
        self.assertEqual(result["mismatches"],[])
        self.assertEqual(result["planned"], [
            [0,0,0,0,0,0], [1,30,-143,13,2283,2706], [2,30,-143,13,2362,2713],
            [3,0,0,0,0,0], [4,0,0,0,0,0]])

    def test_shift_breaks_cancellation(self):
        for order, expected in (("01",[158,158,161,158,158]),("11",[158,162,83,158,158])):
            samples = [self.results["entries"][f"{order}-{corner}-next_vipos240-silent-2"]
                       for corner in service.loads.CORNERS]
            observed = [d[2]-c[2]-b[2]+a[2] for a,b,c,d in zip(*samples,strict=True)]
            self.assertEqual(observed,expected)

    def test_fail_closed(self):
        key = "01-elf-plain-next_vipos240-silent-2"
        for vector in ("drop", "wrong_shift", "swap", "wrong_runner"):
            report = deepcopy(self.results)
            samples = report["entries"][key]
            if vector == "drop":
                samples.pop()
            elif vector == "wrong_shift":
                samples[1][0][4] += 9
            elif vector == "swap":
                samples[3],samples[4] = samples[4],samples[3]
            else:
                report["runners"]["00"] = report["runners"]["01"]
            with self.assertRaises(ValueError):
                checks.compare(self.plan,self.base,report)
        report = deepcopy(self.results)
        report["entries"][key][1][1] = "0"*64
        report["entries"][key][3][2] += 1
        self.assertEqual(checks.compare(self.plan,self.base,report),[[key,1],[key,3]])
