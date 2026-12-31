"""Freeze inputs, capture fresh default-mode observations, or check saved logs."""
import argparse
import csv
import io
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile

from .freeze import ROOT, RUNNER, digest, encode, image, plan, require
from .score import compare, summary


def utc():
    return datetime.now(timezone.utc).isoformat()


def launch(args, frozen, pair):
    case, archive = pair
    directory = args.out / "raw" / case["group"] / case["profile"]
    directory.mkdir(parents=True)
    saved = int(archive["engines"]["rattlen64"]["nonce"], 16)
    nonce = saved if frozen["lane"] == "archived" else secrets.randbelow(2**64 - 1) + 1
    require(nonce and (nonce == saved) == (frozen["lane"] == "archived"), "wrong nonce lane")
    rom = image(args.root, case)
    started = utc()
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        boot = Path(tmp) / "boot.z64"
        with boot.open("xb") as handle:
            handle.write(rom)
            handle.seek(frozen["nonce_offset"])
            handle.write(nonce.to_bytes(8, "big"))
        try:
            proc = subprocess.run([args.runner, *frozen["argv"][1:]], cwd=tmp,
                                  capture_output=True, timeout=case["timeout_seconds"])
            code, log, err = proc.returncode, proc.stdout, proc.stderr
        except subprocess.TimeoutExpired as exc:
            code, log, err = None, exc.stdout or b"", exc.stderr or b""
    meta = dict(start=started, end=utc(), nonce=f"{nonce:016x}", exit=code)
    (directory / "stdout").write_bytes(log)
    (directory / "stderr").write_bytes(err)
    (directory / "meta.json").write_bytes(encode(meta))


def score(directory, pair, seen, lane):
    case, archive = pair
    folder = directory / case["group"] / case["profile"]
    raw = (folder / "meta.json").read_bytes()
    meta = json.loads(raw)
    require(isinstance(meta, dict), "metadata object")
    require(set(meta) == {"start", "end", "nonce", "exit"} and raw == encode(meta), "metadata")
    require(isinstance(meta["nonce"], str) and re.fullmatch("[a-f0-9]{16}", meta["nonce"]),
            "nonce format")
    require(all(isinstance(meta[k], str) for k in ("start", "end")), "clock format")
    nonce = int(meta.pop("nonce"), 16)
    require(nonce and nonce not in seen, "missing or repeated nonce")
    saved = int(archive["engines"]["rattlen64"]["nonce"], 16)
    require((saved == nonce) == (lane == "archived"), "wrong nonce lane")
    seen.add(nonce)
    code = meta["exit"]
    require(type(code) is int or code is None, "exit code")
    times = [datetime.fromisoformat(meta[k]) for k in ("start", "end")]
    require(all(t.tzinfo == timezone.utc for t in times) and times[0] <= times[1], "clock")
    log = (folder / "stdout").read_bytes()
    err = (folder / "stderr").read_bytes()
    result = compare(case, archive, code, log, nonce)
    return dict(group=case["group"], profile=case["profile"], stdout_sha256=digest(log),
                stderr_sha256=digest(err), meta_sha256=digest(raw), **meta, **result)


def receipt(args, frozen, pairs):
    raw = args.out / "raw"
    expected = {f"{case['group']}/{case['profile']}" for case, _ in pairs}
    require({p.relative_to(raw).as_posix() for p in raw.glob("*/*")} == expected, "raw inventory")
    seen = set()
    results = [score(raw, pair, seen, frozen["lane"]) for pair in pairs]
    require(digest(args.runner.read_bytes()) == RUNNER, "binary changed")
    return dict(plan_sha256=digest(encode(frozen)), results=results, summary=summary(results))


def changed_csv(frozen, results):
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(("group", "profile", "status", "before_steps", "after_steps", "records",
                     "changed", "all_available_before", "all_available_after",
                     "rom_sha256", "before_records_sha256", "after_records_sha256"))
    for case, result in zip(frozen["cases"], results, strict=True):
        if result["status"] == "exact":
            continue
        old, new = case["baseline"], result.get("actual", {})
        changes = result.get("changes")
        counts = ["", "", ""]
        if changes is not None:
            matches = [set(change["peers"].values()) for change in changes]
            counts = [len(changes), matches.count({"before"}), matches.count({"after"})]
        writer.writerow((case["group"], case["profile"], result["status"], old["steps"],
                         new.get("steps", result.get("steps", "")), old["records"], *counts,
                         case["rom_sha256"], old["records_sha256"], new.get("records_sha256", "")))
    return stream.getvalue().encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "run", "verify"))
    for flag in ("root", "runner", "out"):
        parser.add_argument("--" + flag, type=lambda s: Path(s).resolve(), required=True)
    parser.add_argument("--lane", choices=("archived", "fresh"), required=True)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=4)
    args = parser.parse_args()
    require(not args.out.is_relative_to(ROOT) and not args.out.is_relative_to(args.root),
            "use a new private directory outside the checkout and corpus")
    frozen, pairs = plan(args.root, args.runner, args.lane)
    manifest = args.out / "plan.json"
    report = args.out / "receipt.json"
    if args.action == "freeze":
        args.out.mkdir(mode=0o700)
        manifest.write_bytes(encode(frozen))
        print("plan", digest(encode(frozen)), len(pairs))
        return 0
    require(manifest.read_bytes() == encode(frozen), "freeze mismatch")
    if args.action == "run":
        require(not report.exists(), "output exists")
        (args.out / "raw").mkdir(mode=0o700)
        with ThreadPoolExecutor(args.workers) as pool:
            list(pool.map(lambda p: launch(args, frozen, p), pairs))
    result = receipt(args, frozen, pairs)
    changes = changed_csv(frozen, result["results"])
    result["changes_sha256"] = digest(changes)
    for path, data in [(report, encode(result)), (args.out / "changes.csv", changes)]:
        if args.action == "run":
            with path.open("xb") as handle:
                handle.write(data)
        require(path.read_bytes() == data, "receipt mismatch " + path.name)
    print("receipt", digest(encode(result)), json.dumps(result["summary"], sort_keys=True))
    return int(any(r["status"] != "exact" for r in result["results"]))


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError) as exc:
        print(f"invalid replay: {exc}", file=sys.stderr)
        raise SystemExit(2)
