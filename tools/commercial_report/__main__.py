"""Compare two independently verified, frozen C1 batches without running a ROM."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from tools import commercial_sweep as sweep
from tools.commercial_sweep import CONTROL, FULL, digest, encoded, inputs, require


def pinned(path, expected):
    require(path.is_file() and not path.is_symlink(), "missing evidence")
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == expected, "wrong external pin")
    return raw


def check_plan(plan):
    require(plan["streams"] == inputs.STREAMS and len(plan["cases"]) == sum(inputs.STREAMS.values())
            and plan["cycles"] == [CONTROL, FULL] and plan["vi_limit"] == 10_000
            and plan["mode"] == "default" and plan["boot"] == "PowerOn::ipl3_8mb_for_rom"
            and plan["ram_bytes"] == 8388608, "wrong scope")
    source = plan["provenance"]
    for field, value in (("manifest", inputs.MANIFEST), ("classifier", inputs.CLASSIFIER),
                         ("identities", inputs.IDENTITIES), ("wave4", inputs.WAVE4),
                         ("wave5", inputs.WAVE5)):
        require(source[field + "_sha256"] == value, "wrong input")
    for field in ("source", "diff", "crates", "runner", "build_log"):
        require(re.fullmatch("[0-9a-f]{64}", source[field + "_sha256"]), "missing provenance")
    cases = plan["cases"].values()
    require(len({case["rom_sha256"] for case in cases}) == len(cases)
            and Counter(case["source"] for case in cases) == inputs.STREAMS, "duplicate or missing input")
    for case in cases:
        for field in ("rom_sha256", "pad_sha256"):
            require(re.fullmatch("[0-9a-f]{64}", case[field]), "missing identity")
        require(case["controller_mask"] == 1 and case["pad_size"] >= 0
                and (case["source"] == "tas") == bool(case["pad_size"]), "invalid stream")


def timestamp(value):
    stamp = datetime.fromisoformat(value)
    require(stamp.tzinfo == timezone.utc and stamp.isoformat() == value, "invalid verifier UTC time")
    return stamp


def verified(arguments):
    directory, plan_pin, report_pin, stdout, verify_pin = arguments
    root = Path(directory)
    raw = pinned(root / "plan.json", plan_pin)
    plan = json.loads(raw)
    require(raw == encoded(plan), "noncanonical plan")
    check_plan(plan)
    report_bytes = pinned(root / "report.json", report_pin)
    log = pinned(Path(stdout), verify_pin)
    verify = json.loads(log)
    fields = {"action", "expected", "groups", "status", "plan_sha256", "report_sha256",
              "jobs", "started_utc", "finished_utc"}
    require(verify.keys() == fields and type(verify["jobs"]) is int and verify["jobs"] > 0
            and timestamp(verify["started_utc"]) < timestamp(verify["finished_utc"]),
            "invalid verification metadata")
    require(log == (json.dumps(verify, sort_keys=True) + "\n").encode()
            and verify["action"] == "verify" and verify["plan_sha256"] == plan_pin
            and verify["report_sha256"] == report_pin, "unmatched original verification")
    for steps in (CONTROL, FULL):
        phase = root / str(steps)
        require(phase.is_dir() and not phase.is_symlink(), "missing phase")
    controls = sweep.read_phase(root, plan, CONTROL, {})
    rows = sweep.read_phase(root, plan, FULL, controls)
    report = sweep.summary(plan, rows)
    require(report_bytes == encoded(report), "report mismatch")
    for key, expected in (("status", report["status"]), ("expected", inputs.STREAMS),
                          ("groups", report["groups"])):
        require(encoded(verify[key]) == encoded(expected), "verification mismatch")
    evidence = dict(plan_sha256=plan_pin, report_sha256=report_pin,
                    verify_sha256=verify_pin, provenance=plan["provenance"])
    return plan, controls, rows, report, evidence


def compare(first, second, left, right):
    def shared(plan):
        source = plan["provenance"]
        return plan | {"provenance": {k: source[k] for k in ("revision", "crates_sha256")}}

    require(not first.samefile(second), "reused batch")
    require(encoded(shared(left[0])) == encoded(shared(right[0])), "different inputs or core")
    for index, steps in enumerate((CONTROL, FULL), 1):
        for slug, row in left[index].items():
            a, b = (root / str(steps) / slug / "stdout" for root in (first, second))
            raw = a.read_bytes()
            require(not a.samefile(b) and raw == b.read_bytes()
                    and sha256(raw).hexdigest() == row["stdout_sha256"]
                    == right[index][slug]["stdout_sha256"], "raw log divergence")
            # Both stderr files must already be empty for sweep.receipt to succeed.


def measurements(row):
    data = row["telemetry"]
    fields = ("cycles", "vi", "sp_tasks_run", "rdp_cmds", "commands", "ctrl_polls", "p1_reads",
              "with_pad", "samples", "unique_fb_crcs", "frame_changes", "stall", "exc0", "confirmed")
    keys = ("active", "clean", "strict_gameplay", "status", "changing", "consumed", "polled",
            "p1_read", "newly_nonclean", "newly_inactive", "control_sha256", "stdout_sha256")
    return {k: row[k] for k in keys} | {k: data[k] for k in fields} | dict(
        identity=row["identity"], supplied_samples=row["identity"]["pad_size"] // 4,
        frame_series_sha256=sha256(encoded([[w["cycles"], w["vi"], w["crc"]]
                                            for w in data["windows"]])).hexdigest())


def changes(rows):
    diff = {key: [] for key in ("newly_nonclean", "newly_inactive", "newly_clean", "newly_active",
                                 "status_changed", "inactive_controls", "unconsumed_tas")}
    for slug, row in sorted(rows.items()):
        case = row["identity"]
        active = case["historical_vi"] > 100 and case["historical_sp"] > 0
        flags = dict(newly_nonclean=row["newly_nonclean"], newly_inactive=row["newly_inactive"],
                     newly_clean=row["clean"] and case["historical_status"] != inputs.CLEAN,
                     newly_active=row["active"] and not active, inactive_controls=not active,
                     status_changed=case["historical_status"] != row["status"],
                     unconsumed_tas=case["source"] == "tas" and not row["consumed"])
        for field, value in flags.items():
            if value:
                diff[field].append(slug)
    return diff


def score(primary, repeat):
    left, right = verified(primary), verified(repeat)
    require(primary[4] != repeat[4] and not Path(primary[3]).samefile(repeat[3]),
            "reused verification")
    compare(Path(primary[0]), Path(repeat[0]), left, right)
    plan, controls, rows, summary, evidence = left
    totals = summary["groups"]["all"]
    gates = dict(active=totals["active"] == totals["expected"], clean=totals["clean"] == totals["expected"],
                 no_regression=not (summary["newly_nonclean"] or summary["newly_inactive"]))
    cases = {}
    for slug, row in rows.items():
        cases[slug] = measurements(row) | dict(
            control_stdout_sha256=controls[slug]["stdout_sha256"],
            receipt_sha256=summary["receipts"][slug],
            repeat_control_sha256=right[2][slug]["control_sha256"],
            repeat_receipt_sha256=right[3]["receipts"][slug])
    groups = {}
    for name, group in summary["groups"].items():
        subset = [r for r in cases.values() if name == "all" or r["identity"]["source"] == name]
        groups[name] = group | {k: sum(r[k] for r in subset) for k in (
            "ctrl_polls", "p1_reads", "with_pad", "samples", "supplied_samples", "frame_changes")}
    history = [r["identity"] for r in cases.values()]
    previous = dict(active=sum(c["historical_vi"] > 100 and c["historical_sp"] > 0 for c in history),
                    clean=sum(c["historical_status"] == inputs.CLEAN for c in history))
    return dict(status="complete diagnostic only", gates=gates, groups=groups, cases=cases,
                historical=previous, statuses=dict(Counter(r["status"] for r in cases.values())),
                primary=evidence, repeat=right[4], diff=changes(rows),
                raw_pairs=len(cases) * 2, configuration={k: v for k, v in plan.items()
                                                        if k not in ("cases", "provenance")},
                tools={p.relative_to(sweep.ROOT).as_posix(): digest(p) for p in map(Path, (
                    __file__, sweep.__file__, inputs.__file__, sweep.c1.__file__,
                    sweep.ROOT / "tools/rom_runner/checkpoint.py"))})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for role in ("primary", "repeat"):
        parser.add_argument("--" + role, nargs=5, required=True,
                            metavar=("BATCH", "PLAN_SHA256", "REPORT_SHA256", "VERIFY_LOG", "VERIFY_SHA256"))
    args = parser.parse_args(argv)
    try:
        result = score(args.primary, args.repeat)
    except (OSError, ValueError, LookupError, TypeError, AttributeError, OverflowError) as error:
        print(json.dumps(dict(status="subset or invalid evidence", expected=inputs.STREAMS,
                              reason=type(error).__name__)), file=sys.stderr)
        return 1
    sys.stdout.write(encoded(result).decode())
    return 0 if all(result["gates"].values()) else 2


if __name__ == "__main__":
    raise SystemExit(main())
