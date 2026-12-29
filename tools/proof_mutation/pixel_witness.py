"""Replay pixel edits on the frozen RDP and VI implementations, without proving."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile

import mutate

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1] / "crates"
TREE = "bbf5e9833d487b22ceefd51fd35a2c8a70ab9dbc19201df5ea3c9628db42ef23"
PLANS = {
    "new-holdout-after": "1000f9bfab8757e3b6f8c3a0557442a70b0f1237dd20f14625d38d9d5ed2239d",
    "hourly-final-architecture": "ad9406db75b83fbbd43cb92c93061004ca1b38bfc00702814bb80e3f478a3f9e",
}
IMPROVED = {"rdp-E3", "rdp-E5", "rdp-E6", "rdp-E8", "vi_ai-E1", "vi_ai-E7", "vi_ai-E9"}
EXPECTED = {
    "rdp-reset": 128, "rdp-irq": 0, "rdp-scissor": 0, "rdp-field": 0,
    "rdp-triangles": 1, "rdp-rectangles": 1, "rdp-pipe": 1, "rdp-tile": 1, "rdp-z": 4660,
    "rdp-partial": 2, "rdp-partial-status": 232, "rdp-cmd-busy": 1, "rdp-pipe-busy": 1,
    "rdp-bufbusy": 1, "rdp-pipebusy": 1, "rdp-done": 1, "rdp-current": 24,
    "rdp-clock": 2, "rdp-executed": 1, "rdp-set": 135, "rdp-clear": 128,
    "rdp-zero-off": 128, "rdp-zero-on": 135, "rdp-both-off": 128, "rdp-both-on": 135,
    "rdp-resume": 488, "rdp-cleared": 392, "rdp-clock-clear": 0,
    "vi-coverage": 55, "vi-wrap": 1, "vi-latch": 1, "vi-field": 0, "vi-line": 0,
    "vi-frames": 1, "vi-even": 1, "vi-progressive": 0, "vi-period": 2976, "vi-early": 0,
    "vi-residue": 1, "vi-miss": 0, "vi-next": 1,
}


def sample():
    selected, excluded = [], {}
    for name, fingerprint in PLANS.items():
        data = (HERE / (name + ".json")).read_bytes()
        plan = json.loads(data)
        if sha256(data).hexdigest() != fingerprint or plan["crates_sha256"] != TREE:
            raise ValueError(f"unexpected plan {name}")
        proof = mutate.checked_results(plan, (HERE / (name + ".jsonl")).read_text().splitlines())
        if any(proof[k]["verdict"] != "survived" for k in ("base-n64", "base-history")):
            raise ValueError(f"failed proof control {name}")
        for row in plan["mutants"]:
            key = row["id"]
            if name == "hourly-final-architecture" and key not in IMPROVED:
                continue
            verdict = proof[key]["verdict"]
            if key in IMPROVED and verdict != "killed":
                raise ValueError(f"unexpected proof result {key}")
            if verdict in ("killed", "survived"):
                selected.append(dict(**row, proof=verdict))
            else:
                excluded[key] = verdict
    ids = {r["id"] for r in selected}
    if len(ids) != len(selected) or ids | excluded.keys() != IMPROVED | {f"new-{i:03}" for i in range(1, 72)}:
        raise ValueError("unexpected pixel mutation set")
    return selected, excluded


def prepare(tmp, row, witness):
    for crate in ("rdp", "vi_ai"):
        shutil.copytree(ROOT / crate, tmp / crate, ignore=shutil.ignore_patterns("target"))
    if row:
        path = tmp / row["file"]
        lines = path.read_text().splitlines(True)
        at = row["line"] - 1
        if lines[at] != row["before"]:
            raise ValueError(f"source drift at {row['id']}")
        lines[at] = row["after"]
        path.write_text("".join(lines))
    package = tmp / "pixel_witness"
    (package / "src").mkdir(parents=True)
    packages = {"rattlen64_" + c: dict(version="0.1.0", path="../" + c) for c in ("rdp", "vi_ai")}
    manifest = dict(name="pixel_witness", version="0.1.0", packages=packages,
                    crates={"pixel_witness": dict(path=".", deps=["std", *packages])})
    (package / "Rattle.json").write_text(json.dumps(manifest))
    (package / "src/main.rt").write_bytes(witness)
    return package


def decode(text):
    values = {}
    for line in text.splitlines():
        if line.startswith(("vi-", "rdp-")):
            key, value = line.split()
            if key in values:
                raise ValueError(f"duplicate observation {key}")
            values[key] = int(value)
    if values.keys() != EXPECTED.keys():
        raise ValueError(f"missing or extra observations {sorted(values.keys() ^ EXPECTED.keys())}")
    return values


def execute(package, timeout):
    env = dict(os.environ, ANTT_CACHE_DIR=str(package.parent / "cache"),
               RAYON_NUM_THREADS="1", CARGO_BUILD_JOBS="1")
    env.pop("CARGO_TARGET_DIR", None)
    with subprocess.Popen(["cargo-rattle", "run", "-q"], cwd=package,
                          env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, start_new_session=True) as proc:
        try:
            out, err = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            return dict(status="timeout")
        if proc.returncode:
            message = (err or out).replace(str(package.parent), "<scratch>")
            return dict(status="error", rc=proc.returncode, diagnostic=message[-1200:])
    return dict(status="ok", values=decode(out))


def observe(row, witness, timeout):
    try:
        with tempfile.TemporaryDirectory(prefix="pixel-witness-") as name:
            package = prepare(Path(name), row, witness)
            result = execute(package, timeout)
    except (ValueError, OSError) as exc:
        return dict(status="error", diagnostic=str(exc))
    if row and result["status"] == "ok":
        diff = {k: v for k, v in result["values"].items() if v != EXPECTED[k]}
        return dict(status="changed" if diff else "unchanged", changes=diff)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, choices=range(1, 7), default=4)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--control", action="store_true", help="run the intact control only")
    args = parser.parse_args()
    if args.timeout < 1 or mutate.digest(ROOT) != TREE:
        parser.error("expected a positive timeout and the pinned 6efac93 crates")
    rows, excluded = ([], {}) if args.control else sample()
    witness = (HERE / "pixel_witness.rt").read_bytes()
    base = observe(None, witness, args.timeout)
    if base.get("values") != EXPECTED:
        raise SystemExit(f"unexpected control {base}")
    results = {}
    with ThreadPoolExecutor(args.workers) as pool:
        observations = pool.map(lambda row: observe(row, witness, args.timeout), rows)
        for row, item in zip(rows, observations, strict=True):
            results[row["id"]] = dict(proof=row["proof"], **item)
            print(row["id"], item["status"], file=sys.stderr, flush=True)
    if mutate.digest(ROOT) != TREE:
        raise ValueError("sources changed during replay")
    counts = Counter(r["status"] for r in results.values())
    summary = {k: counts[k] for k in ("changed", "unchanged", "timeout", "error")}
    unresolved = counts["unchanged"] + counts["timeout"] + counts["error"]
    print(json.dumps(dict(crates_sha256=TREE, witness_sha256=sha256(witness).hexdigest(),
                          timeout_seconds=args.timeout, base=base["values"], excluded=excluded,
                          results=results, summary=summary, unresolved=unresolved), indent=2))
    raise SystemExit(int(bool(counts["timeout"] or counts["error"])))


if __name__ == "__main__":
    main()
