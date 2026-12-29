"""Build and run the standalone EMUX-only SI overlap regression locally."""
import argparse
import hashlib
import json
from pathlib import Path
import secrets
import subprocess
import tempfile

import check_overlap
import run

HERE = Path(__file__).resolve().parent
PROFILE = "next_overlap"
GROUP = (2800, 2801, [5, 12, 12, 3])
MAGIC, POISON = 0x4F564C31, 0xDEADBEEF
KEYS = [(cid, i) for cid, count in enumerate(GROUP[2], 2800) for i in range(count)]


def expected(pipeline, warm):
    if pipeline and warm:
        # Same-image primer raised bit 3. No address programming or requests.
        return [1, 8, 0] + [POISON]*26 + [0, 8, 0]
    early = 1 if pipeline else 0x1000
    error = 8 if pipeline else 0
    rows = [MAGIC, 0, 0, 0, 0]
    for addr, flag in ((0x2B0100, 0), (0x2B0200, error)):
        rows.extend([addr, early, int(bool(flag)), early | flag, 0x1000 | flag, 2,
                     0x1357, 0x2468, 0, addr, flag, 0])
    return rows + [0, error, 0]


def diagnose(values, pipeline, warm):
    if len(values) != len(KEYS) or any(type(v) is not int or not 0 <= v < 2**32 for v in values):
        raise ValueError("invalid overlap observation")
    mismatch = [dict(case=cid, index=i, expected=w, observed=v)
                for (cid, i), w, v in zip(KEYS, expected(pipeline, warm), values) if v != w]
    clean = values[29] == 0 and values[30] in (0, 8) and values[31] == 0
    outcome = "invalid"
    if clean and not mismatch:
        outcome = ("entry-refused" if values[0] == 1 else
                   "busy-reissue" if values[19] else "completed-before-reissue")
    return dict(outcome=outcome, cleanup=clean, stage=values[0],
                differences=mismatch, unresolved=len(mismatch))


def observations(rows):
    if len(rows) != len(KEYS):
        raise ValueError("incomplete overlap session")
    for seq, ((cid, index), row) in enumerate(zip(KEYS, rows), 1):
        if len(row) != 8 or row[:6] != (seq, cid, index, 0, 0, 0) or row[7] != 0:
            raise ValueError("unexpected overlap record")
    return [r[6] for r in rows]


def build(directory):
    targets = [str(directory / (check_overlap.NAME + ext)) for ext in (".dis", ".z64")]
    subprocess.run(["make", "-s", f"BUILD_DIR={directory}", *targets], cwd=HERE,
                   check=True, stdout=subprocess.PIPE, timeout=120)
    check_overlap.check(directory)


def leg(runner, images, out, pipeline, warm):
    out.mkdir()
    if PROFILE in run.GROUPS or PROFILE in run.PLATFORM:
        raise ValueError("overlap must remain outside normal registration")
    nonce = secrets.randbits(64) or 1
    # Reuse the standard nonce, CRC, sequence and termination checks.
    # The generic non-platform record schema carries observations in aux.
    run.GROUPS[PROFILE] = GROUP
    try:
        rows = run.run(runner, PROFILE, "-silent", out, nonce, pipeline, images, warm)
    finally:
        del run.GROUPS[PROFILE]
    values = observations(rows)
    report = diagnose(values, pipeline, warm)
    meta = json.loads((out / (check_overlap.NAME + ".json")).read_text())
    report.update(steps=meta["steps"], runner_sha256=meta["runner_sha256"],
                  rom_sha256=meta["rom_sha256"], nonce=meta["nonce"],
                  log_sha256=hashlib.sha256((out / (check_overlap.NAME + ".log")).read_bytes()).hexdigest())
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runner", type=Path, required=True, help="cold EMUX model executable")
    parser.add_argument("--warm-runner", type=Path, help="optional same-image warm primer executable")
    parser.add_argument("--output", type=Path, required=True, help="new evidence directory")
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True)
    reports = {}
    with tempfile.TemporaryDirectory(prefix="overlap-model-") as tmp:
        build(Path(tmp))
        for warm, runner in ((False, args.runner), (True, args.warm_runner)):
            if runner is None:
                continue
            for pipeline in (False, True):
                key = ("warm-" if warm else "cold-") + ("pipeline" if pipeline else "default")
                reports[key] = leg(runner.resolve(), Path(tmp), out / key, pipeline, warm)
                if reports[key]["outcome"] == "invalid":
                    break
            if reports[key]["outcome"] == "invalid":
                break
    summary = json.dumps(reports, indent=2) + "\n"
    (out / "summary.json").write_text(summary)
    print(summary, end="")
    if any(r["outcome"] == "invalid" for r in reports.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
