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
from replay_core import tree_digest, AXIOMS, CRATES, STEP_LIMIT


def require(ok, why):
    if not ok:
        raise ValueError(why)


def check(tree, doc, lane):
    replay = doc["replay"]
    require(tree_digest(tree) == replay["crates_sha256"], "source changed")
    require(replay["checked"] == sum(replay["modules"].values())
            and replay["kernels"] == ["new", "proved"]
            and replay["step_limit"] == STEP_LIMIT and set(replay["crates"]) == set(CRATES)
            and set(replay["allowed_axioms"]) == set(AXIOMS), "different proof scope")
    summary = doc["audit_summary"]
    require(summary["overall_passed"] and summary["hygiene_violations"] == 0
            and summary["crates_proved"] == summary["crates_audited"] == 12
            and summary["mutants_killed"] == summary["mutants_total"] == len(set(doc["standard"])) == 25,
            "invalid standard audit")
    proposed = plan(tree)
    require(proposed == doc["plan"], "different directed edits")
    results = mutate.checked_results(proposed, map(json.dumps, doc["results"]))
    for name in ("base-history", "base-n64"):
        require(results.pop(name)["verdict"] == "survived", "base failed")
    for name, row in results.items():
        expected = "survived" if not lane and name == "timing-11" else "killed"
        require(row["verdict"] == expected, f"unexpected {name} verdict")
    return replay["checked"]


def main():
    for name in ("overlap", "wait"):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            shutil.copytree(ROOT / "crates", root / "crates", ignore=shutil.ignore_patterns("target"))
            def apply(file):
                subprocess.run(["git", "apply", "--include=crates/*", HERE / file],
                               cwd=root, check=True)
            apply("tandem.patch")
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
