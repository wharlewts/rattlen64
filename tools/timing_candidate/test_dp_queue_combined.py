"""Control-site reconstruction and explicit witnesses for the combined DP panel."""
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import dp_queue_combined as panel
from test_dp_queue_reports import check_report

sys.path.insert(0, str(panel.HERE.parents[1] / "tools/lw_sw_witness"))
from prove_repeat_lw import sources


def source_text():
    with TemporaryDirectory() as directory:
        root = Path(directory)
        base, _ = sources(root / "base")
        src = Path("crates")/panel.runner.FILE
        (root/src).parent.mkdir(parents=True)
        shutil.copyfile(base/panel.runner.FILE,root/src)
        stages = ("dp-retirement/tandem-base","lane","dp-retirement","dp_device","dp_device_boundaries",
                  "dp_device_contracts","dp_queue","dp_queue_mmio","dp_queue_bits",
                  "dp_queue_opcode","dp_queue_terminal","dp_queue_backpressure")
        for name in stages:
            patch = panel.HERE/(name+".patch")
            subprocess.run(["git","apply","--include="+src.as_posix(),str(patch)],
                           cwd=root,check=True)
        return (root/src).read_text()


class Combined(unittest.TestCase):
    def test_control_selection(self):
        original = panel.runner.TREE,panel.runner.FAULTS
        with panel.configured():
            src = source_text()
            changes = {panel.runner.mutate(src,name) for name in panel.FAULTS}
            self.assertEqual(len(changes),4)
            self.assertNotIn(src,changes)
            for key,(function,old,new) in panel.FAULTS.items():
                block = src.split("fn "+function+"(",1)[1].split("\n}",1)[0]
                self.assertIn(old,block)
                with self.assertRaises(ValueError):
                    panel.runner.mutate(src+old,key)
                with self.assertRaises(ValueError):
                    panel.runner.verify(key,101,"compiler failed")
        self.assertEqual(original,(panel.runner.TREE,panel.runner.FAULTS))

    def test_control_witnesses(self):
        # Compute the finite projections from the actual changed expressions.
        import re
        for case,op in (("miss-full",41),("miss-pipe",39)):
            _,before,after = panel.FAULTS[case]
            def accepted(expr):
                return {int(k,16) for k in re.findall(r"kind == (0x[0-9A-Fa-f]+)",expr)}
            self.assertEqual(accepted(before),{39,41})
            self.assertEqual(accepted(before)-accepted(after),{op})
        # One remaining word. The second phase is sufficient to issue.
        _,before,after = panel.FAULTS["late-issue"]
        def threshold(expr):
            return int(re.search(r"batch.wrapping_mul\((\d+)\)",expr).group(1))
        self.assertGreaterEqual(1+1,threshold(before))
        self.assertLess(1+1,threshold(after))
        # Depth 26 at age 41 blocks the transfer even though one entry pops.
        _,before,after = panel.FAULTS["early-charge"]
        self.assertNotIn("rdp_tick_div",before)
        self.assertIn("prior == 26 && n64.dp_age == 41",after)
        toggle = int(re.search(r"rdp_tick_div \^ (\d+)",after).group(1))
        for divider in range(256):
            self.assertNotEqual(divider ^ toggle,divider)

    def test_combined_report(self):
        source = source_text()
        text = (panel.HERE/"dp_queue_combined.json").read_text()
        check_report(panel,text,source)
        with self.assertRaises(ValueError):
            check_report(panel,text.replace("killed","proved"),source)
