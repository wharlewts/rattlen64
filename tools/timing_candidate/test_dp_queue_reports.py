"""Recreate the changed source of each directed proof job in all three panels."""
from contextlib import nullcontext
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

import dp_device_contracts as device
import dp_queue as queue
import dp_queue_mmio as mmio


def check_report(panel, raw, source):
    report = json.loads(raw)
    if report["tree"]!=panel.TREE:
        raise ValueError("wrong proof tree")
    with nullcontext() if panel is device else panel.configured():
        jobs = ["baseline",*panel.FAULTS]
        for key,row in zip(jobs,report["cases"],strict=True):
            altered = source if key=="baseline" else device.mutate(source,key)
            checksum = sha256(altered.encode()).hexdigest()
            target = "rattlen64_n64" if key=="baseline" else "rdp_ops-"+panel.FAULTS[key][0]
            expected = dict(case=key,source_sha256=checksum,target=target,
                            verdict="proved" if key=="baseline" else "killed")
            if row!=expected:
                raise ValueError(f"unexpected proof result for {key}")


class QueueReports(unittest.TestCase):
    def test_public_reports(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            src = Path("crates")/queue.runner.FILE
            (root/src).parent.mkdir(parents=True)
            shutil.copyfile(queue.HERE.parents[1]/src,root/src)
            stages = ("tandem","lane","dp-retirement","dp_device","dp_device_boundaries",
                      "dp_device_contracts","dp_queue","dp_queue_mmio")
            panels = {"dp_device_contracts":device, "dp_queue":queue, "dp_queue_mmio":mmio}
            for name in stages:
                patch = queue.HERE/(name+".patch")
                subprocess.run(["git","apply","--include="+src.as_posix(),str(patch)],
                               cwd=root,check=True)
                if name not in panels:
                    continue
                panel = panels[name]
                source = (root/src).read_text()
                receipt = (queue.HERE/(name+".json")).read_text()
                check_report(panel,receipt,source)
                with self.assertRaises(ValueError):
                    check_report(panel,receipt,source+"\n")
                with self.assertRaises(ValueError):
                    check_report(panel,receipt.replace("killed","proved"),source)
