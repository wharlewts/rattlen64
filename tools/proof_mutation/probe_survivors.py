"""Exercise proof survivors in isolated model runners. Never send edits to hardware."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tempfile

import mutate

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests/hw_probes"))
import run


def selection(plan, lines):
    rows = mutate.checked_results(plan, lines)
    if any(rows["base-" + c]["verdict"] != "survived" for c in ("history", "n64")):
        raise ValueError("failed original proof control")
    return [m for m in plan["mutants"] if rows[m["id"]]["verdict"] == "survived"]


def compile_runner(tmp, edit):
    ignore = shutil.ignore_patterns("target")
    crates = tmp / "crates"
    shutil.copytree(ROOT / "crates", crates, ignore=ignore)
    if edit:
        path = crates / edit["file"]
        lines = path.read_text().splitlines(True)
        pos = edit["line"] - 1
        if lines[pos] != edit["before"]:
            raise ValueError("mutation site changed")
        lines[pos] = edit["after"]
        path.write_text("".join(lines))
    package = tmp / "tools/nemu64_runner"
    shutil.copytree(ROOT / "tools/nemu64_runner", package, ignore=ignore)
    env = dict(os.environ, ANTT_CACHE_DIR=str(tmp / "cache"), CARGO_BUILD_JOBS="2",
               RAYON_NUM_THREADS="2")
    env.pop("CARGO_TARGET_DIR", None)
    subprocess.run(["cargo-rattle", "build", "--release"], cwd=package, env=env,
                   stdout=subprocess.DEVNULL, check=True, timeout=900)
    return package / "target/release/nemu64_runner"


def trial(runner, group, pipeline, out):
    try:
        run.run(runner, group, "", out, secrets.randbits(64) or 1, pipeline)
        return None
    except subprocess.TimeoutExpired:
        return dict(status="timeout")
    except subprocess.CalledProcessError as error:
        return dict(status="runner_exit", code=error.returncode)
    except ValueError as error:
        match = re.fullmatch(r"case \((\d+), (\d+)\) failed, expected 0x[0-9a-f]+, got "
                             r"\((\d+), (\d+), (\d+)\)", str(error))
        if match:
            cid, index, flag, expected, actual = map(int, match.groups())
            if expected == run.EXPECTED[cid, index] and actual != expected and flag == 1:
                return dict(status="wrong_word", case=cid, index=index,
                            expected=expected, actual=actual)
        return dict(status="incomplete", reason=str(error)[:128])


def observe(edit):
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        runner = compile_runner(tmp, edit)
        failures = []
        for group in sorted(run.PLATFORM):
            for mode in (False, True):
                problem = trial(runner, group, mode, tmp)
                if problem:
                    failures.append(dict(group=group, pipeline=mode, **problem))
        return dict(id=edit["id"] if edit else "baseline",
                    runner_sha256=sha256(runner.read_bytes()).hexdigest(),
                    attempts=2*len(run.PLATFORM), failures=failures)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("proofs", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    if mutate.digest(ROOT / "crates") != plan["crates_sha256"]:
        raise ValueError("wrong console tree")
    edits = selection(plan, args.proofs.read_text().splitlines())
    with args.out.open("x") as log:
        control = observe(None)
        print(json.dumps(control), file=log, flush=True)
        if control["failures"]:
            raise ValueError("failed original regression control")
        with ThreadPoolExecutor(args.workers) as pool:
            for job in as_completed([pool.submit(observe, m) for m in edits]):
                print(json.dumps(job.result()), file=log, flush=True)


if __name__ == "__main__":
    main()
