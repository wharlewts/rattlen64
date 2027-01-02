"""Reconstruct each measured source tree in isolation and verify archived coverage."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from frame_panel import plan, mutate
import g1_receipt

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


def check_wave4_replays(inspect_tree=None):
    data = ROOT / "docs/validation"
    baseline = json.loads((data / "console-audit.json").read_bytes())["replay"]
    reports = json.loads((data / "wave4-timing-replay.json").read_bytes())
    require(set(reports) == {"overlap", "overlap-lane", "wait", "wait-lane"},
            "missing Wave 4 timing replay")
    gaps, runs = [], set()
    for variant, report in reports.items():
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(ROOT / "crates", root / "crates", ignore=shutil.ignore_patterns("target"))
            patches = ["tandem.patch"]
            if variant.startswith("wait"):
                patches.append("drain.patch")
            if variant.endswith("-lane"):
                patches.append("lane.patch")
            patches.append("timing-contracts.patch")
            for name in patches:
                subprocess.run(["git", "apply", "--no-index", "--include=crates/*", HERE / name],
                               cwd=root, check=True)
            inventory = write_inventory(root / "crates", root)
            result = g1_receipt.verify(variant, root / "crates", HERE / "g1")
            require(result["results_sha256"] not in runs, f"{variant} reuses directed worker output")
            runs.add(result["results_sha256"])
            print(variant, result["killed"], "of 13 directed edits rejected, two clean controls")
            for key, verdict in result["unresolved"].items():
                gap = f"G1 {variant} {key} {verdict}"
                print("OPEN", gap)
                gaps.append(gap)
            if inspect_tree is not None:
                inspect_tree(variant, root / "crates")
        require(inventory == report["inventory"], f"{variant} source inventory differs")
        replay = report["replay"]
        require(replay["crates_sha256"] == inventory["tree"], f"{variant} replay source differs")
        for field in ("crates", "allowed_axioms", "allowed_native", "kernels", "step_limit"):
            require(replay[field] == baseline[field], f"{variant} replay {field} differs")
        validate_modules(replay)
        print(variant, replay["checked"], "current modules per kernel")
    return gaps


ARCHIVED_TIMING_BASE = "eab6a8b"


def main():
    sys.path.insert(0, str(ROOT / 'tools/lw_sw_witness'))
    from prove_repeat_lw import WAVE3_SILICON_TIER1_MUT, materialize, sources
    with tempfile.TemporaryDirectory() as tmp:
        base, _ = sources(Path(tmp))
        for name in ('overlap', 'wait'):
            retired_proof(name, base)

    for name in ("overlap", "wait"):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            materialize(root, WAVE3_SILICON_TIER1_MUT)
            def apply(file):
                overlay = subprocess.check_output(
                    ["git", "show", f"{ARCHIVED_TIMING_BASE}:tools/timing_candidate/{file}"],
                    cwd=ROOT,
                )
                subprocess.run(["git", "apply", "--include=crates/*"],
                               cwd=root, input=overlay, check=True)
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
    check_wave4_replays()
