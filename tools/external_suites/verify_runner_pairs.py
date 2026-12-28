"""Replay the 242 historical default rom_runner observations at their own limits."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile

from run_external_suites import capture_result, sha256_or_none


INVENTORY = Path(__file__).resolve().parents[2] / "docs/validation/runner-pairs.csv"
INVENTORY_SHA256 = "1235b4e8b144420d661bc7bb3185d702401f25e60f6e402f84624d57ccfdc4e4"


def pair_cases(rows, tests):
    """Bind the manifest to the reference by digest and ID, independent of order."""
    roms = [t for t in tests if t["recommended_runner"] == "rom_runner"]
    index = {t["sha256"]: t for t in roms}
    if not rows or len(rows) != len(roms) or len(index) != len(rows):
        raise ValueError("missing, extra or duplicate runner inputs")
    if len({row["image"] for row in rows}) != len(rows):
        raise ValueError("duplicate image name")
    pairs = []
    for row in rows:
        test = index.pop(row["sha256"], None)
        if test is None or test["id"] != row["image"]:
            raise ValueError(f"input mismatch for {row['image']}")
        if any(int(row[k]) != test["detection"][k] for k in ("width", "height")):
            raise ValueError(f"geometry mismatch for {row['image']}")
        pairs.append((row, Path(test["rom_path"])))
    return pairs


def replay(runner, row, path):
    if sha256_or_none(path) != row["sha256"]:
        raise ValueError("changed ROM")
    with tempfile.TemporaryDirectory() as tmp:
        frame = Path(tmp) / "frame.rgba"
        proc = subprocess.run([runner, path, row["step_budget"], frame, row["width"],
                               row["height"]], capture_output=True, check=True, timeout=500)
        if proc.stderr:
            raise ValueError("unexpected runner diagnostics")
        steps, halt, _ = capture_result(proc.stdout.decode(), int(row["step_budget"]), False)
        if frame.stat().st_size != 4 * int(row["width"]) * int(row["height"]):
            raise ValueError("wrong framebuffer length")
        actual = dict(steps=str(steps), halt=halt, stdout_sha256=sha256(proc.stdout).hexdigest(),
                      frame_sha256=sha256_or_none(frame))
    changed = [k for k, v in actual.items() if row[k] != v]
    return dict(actual=actual, changed=changed, status="mismatch" if changed else "matched")


def compare(runner, pair):
    row, path = pair
    try:
        result = replay(runner, row, path)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        result = dict(status="error", detail=str(exc))
    return dict(image=row["image"], sha256=row["sha256"], step_budget=int(row["step_budget"]),
                **result)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "runner", "out"):
        ap.add_argument("--" + name, type=Path, required=True)
    ap.add_argument("--workers", type=int, default=1)
    args = ap.parse_args()
    if args.workers < 1:
        ap.error("workers must be positive")
    if sha256_or_none(INVENTORY) != INVENTORY_SHA256:
        ap.error("reference inventory changed")
    with INVENTORY.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    manifest = args.manifest.read_bytes()
    pairs = pair_cases(rows, json.loads(manifest)["tests"])
    runner = args.runner.resolve(strict=True)
    before = sha256_or_none(runner)
    args.out.mkdir(parents=True, exist_ok=False)
    meta = dict(runner_sha256=before, inventory_sha256=INVENTORY_SHA256,
                manifest_sha256=sha256(manifest).hexdigest(), workers=args.workers,
                domain="I_synthetic", reset="NTSC post-IPL3", memory_bytes=8 << 20,
                controller="neutral, no updates", pipeline=False, timing="UNPINNED")
    (args.out / "manifest.json").write_text(json.dumps(meta, indent=2) + "\n")
    with ThreadPoolExecutor(args.workers) as pool, (args.out / "results.jsonl").open("x") as out:
        matched = 0
        for item in pool.map(lambda pair: compare(runner, pair), pairs):
            print(json.dumps(item), file=out, flush=True)
            matched += int(item["status"] == "matched")
    if before != sha256_or_none(runner):
        raise SystemExit("runner changed during replay")
    print(f"{matched}/{len(rows)} matched, {len(rows)-matched} unresolved")
    return matched == len(rows)


if __name__ == "__main__":
    raise SystemExit(int(not main()))
