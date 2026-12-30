"""Reconstruct each measured source tree in isolation and verify archived coverage."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from frame_panel import plan, mutate

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools/verify_cleanroom"))
from check_dashboard import validate, validate_modules
from proof_jobs import write_inventory


def require(ok, why):
    if not ok:
        raise ValueError(why)


def check(tree, doc, lane):
    replay = doc["replay"]
    with tempfile.TemporaryDirectory() as tmp:
        inventory = write_inventory(tree, Path(tmp))
    validate(dict(replay=replay, inventory=inventory, audit=doc["audit_summary"],
                  rejected=doc["standard"]), inventory)
    validate_modules(replay)
    proposed = plan(tree)
    require(proposed == doc["plan"], "different directed edits")
    results = mutate.checked_results(proposed, map(json.dumps, doc["results"]))
    for name in ("base-history", "base-n64"):
        require(results.pop(name)["verdict"] == "survived", "base failed")
    for name, row in results.items():
        expected = "survived" if not lane and name == "timing-11" else "killed"
        require(row["verdict"] == expected, f"unexpected {name} verdict")
    return replay["checked"]


def retired_proof(name, base):
    stages = [
        ('', ['dp-retirement.patch']),
        ('-queue', ['dp_device.patch', 'dp_device_boundaries.patch', 'dp_device_contracts.patch',
                    'dp_queue.patch', 'dp_queue_mmio.patch']),
        ('-bits', ['dp_queue_bits.patch']),
        ('-combined', ['dp_queue_opcode.patch', 'dp_queue_terminal.patch', 'dp_queue_backpressure.patch']),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copytree(base, root / 'crates', ignore=shutil.ignore_patterns('target'))
        patches = ['dp-retirement/tandem-base.patch']
        if name == 'wait':
            patches.append('dp-retirement/drain-base.patch')
        for patch in (*patches, 'lane.patch'):
            subprocess.run(['git', 'apply', '--no-index', '--include=crates/*', HERE / patch],
                           cwd=root, check=True)
        for suffix, extra in stages:
            for patch in extra:
                subprocess.run(['git', 'apply', '--no-index', '--include=crates/*', HERE / patch],
                               cwd=root, check=True)
            path = HERE / 'dp-retirement' / f'{name}{suffix}-proof.json'
            total = check(root / 'crates', json.loads(path.read_bytes()), True)
            print('retirement', name + suffix, total, 'modules, source and directed verdicts consistent')


def main():
    sys.path.insert(0, str(ROOT / 'tools/lw_sw_witness'))
    from prove_repeat_lw import sources
    with tempfile.TemporaryDirectory() as tmp:
        base, _ = sources(Path(tmp))
        for name in ('overlap', 'wait'):
            retired_proof(name, base)

    for name in ("overlap", "wait"):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            shutil.copytree(ROOT / "crates", root / "crates", ignore=shutil.ignore_patterns("target"))
            def apply(file):
                subprocess.run(["git", "apply", "--include=crates/*", HERE / file],
                               cwd=root, check=True)
            apply("tandem.patch")
            apply("repeat-format.patch")
            if name == "wait":
                apply("drain.patch")
            for lane in (False, True):
                if lane:
                    apply("lane.patch")
                key = name + ("-lane" if lane else "")
                report = json.loads((HERE / (key + "-proof.json")).read_bytes())
                total = check(root / "crates", report, lane)
                print(key, total, "modules, source and directed verdicts consistent")


if __name__ == "__main__":
    main()
