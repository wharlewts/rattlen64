"""Collect or recheck the complete private C1 diagnostic inventory."""
import argparse
from datetime import datetime, timezone
import fcntl
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from tools.commercial_sweep import (CONTROL, FULL, ROOT, digest, encoded, execute, inputs,
                                    inventory, read_phase, require, summary)


def save(out, name, value, verify):
    path = out / name
    data = encoded(value)
    if verify or path.exists():
        require(path.is_file() and not path.is_symlink() and path.read_bytes() == data,
                "missing or stale " + name)
    else:
        with tempfile.NamedTemporaryFile(dir=out / "attempts", delete=False) as temp:
            temp.write(data)
        Path(temp.name).rename(path)


def process(args):
    out = args.out
    verify = args.action == "verify"
    records, plan = inventory(args)
    if args.action == "plan":
        for name in ("attempts", str(CONTROL), str(FULL)):
            (out / name).mkdir(exist_ok=True)
    for name in ("attempts", str(CONTROL), str(FULL)):
        require((out / name).is_dir() and not (out / name).is_symlink(), "invalid output layout")
    save(out, "plan.json", plan, args.action != "plan")
    result = dict(status="plan only", expected=inputs.STREAMS, plan_sha256=digest(out / "plan.json"))
    if args.action == "plan":
        return result
    if args.action == "controls":
        execute(args, plan, records, CONTROL, {})
        result.update(status="controls only")
    else:
        controls = read_phase(out, plan, CONTROL, {})
        if verify:
            rows = read_phase(out, plan, FULL, controls)
        else:
            rows = execute(args, plan, records, FULL, controls)
    require(inventory(args)[1] == plan, "source or inventory drift")
    save(out, "plan.json", plan, True)
    if args.action != "controls":
        report = summary(plan, rows)
        save(out, "report.json", report, verify)
        result.update(status=report["status"], groups=report["groups"],
                      report_sha256=digest(out / "report.json"))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "controls", "run", "verify"])
    for name in ("fleet", "roms", "runner", "out", "pads", "identities", "build-log"):
        parser.add_argument("--" + name, type=Path, required=name in ("fleet", "roms", "runner", "out"))
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--timeout", type=int, default=1200)
    args = parser.parse_args(argv)
    try:
        require(args.timeout > 0 and args.jobs > 0, "positive timeout and jobs required")
        require(not args.out.resolve().is_relative_to(ROOT), "use private scratch outside repo")
        if args.action == "plan":
            args.out.mkdir(mode=0o700, exist_ok=True)
        with (args.out / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            start = datetime.now(timezone.utc).isoformat()
            result = process(args)
            result.update(action=args.action, jobs=args.jobs, started_utc=start,
                          finished_utc=datetime.now(timezone.utc).isoformat())
            print(json.dumps(result, sort_keys=True))
    except (OSError, ValueError, OverflowError, subprocess.SubprocessError) as error:
        reason = str(error) if type(error) is ValueError else type(error).__name__
        print(json.dumps(dict(status="subset or invalid evidence", expected=inputs.STREAMS,
                              reason=reason)), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
