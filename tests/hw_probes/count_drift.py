"""Reduce private traces or reconstruct the matched Count and VI observations."""
from argparse import ArgumentParser
from pathlib import Path
import json
import re

from audit_pair import digest, require
import count_drift_replay as replay
from count_drift_trace import Window, check_windows, reduce_events
import count_wake
import drain_ip2 as probe
import drain_qualification_predictions as predictions

ROOT = probe.HERE.parents[1]
TOOL = ROOT / "tools/timing_candidate"
ARCHIVE = TOOL / "count-drift.json"
ARCHIVE_SHA256 = "b1ef5769dc1bea1f5e99ceda6f6cd71c85267d4e840b7bc5999f6f5a59e40a4b"
VI_COLUMNS = ("step before after vi0 vi1 irqs0 irqs1 line0 line1 sync0 sync1 ctrl0 ctrl1 "
              "half_line0 half_line1 remainder")


def published():
    require(digest(ARCHIVE.read_bytes()) == ARCHIVE_SHA256, "changed matched replay")
    return probe.read_report(ARCHIVE)


def scope():
    replay.verify_plan()
    require(digest((probe.HERE / "count_wake_plan.md").read_bytes()) == replay.FOLLOW,
            "changed follow-up")
    return dict(plan=replay.PLAN, follow=replay.FOLLOW, runner=replay.RUNNER,
                instrumented=replay.TRACER, wake_runner=replay.WAKE, images=replay.ROM,
                batches=predictions.RECEIPTS, ranges=predictions.FROZEN_SHA256,
                windows=" ".join(Window._fields), vi=VI_COLUMNS, phase=3, service="wait_first",
                domain="I_boot", reset="warm", primer="same-image", memory_bytes=8<<20,
                max_steps=probe.run.LIMIT, controllers="none", unresolved_hardware_per_observer=22)


def build(folder, batches):
    runs, wake, silent = {}, [], []
    for name, pre, receipt in replay.plans(batches):
        path = folder / name
        require(probe.canonical(probe.read_report(path / "manifest.json")) == probe.canonical(pre),
                "changed inputs")
        baseline = (path / "0.log").read_bytes()
        require(baseline == (path / "1.log").read_bytes(), "instrumentation drift")
        timing = (path / "events.txt").read_bytes()
        row = dict(**replay.decode(pre, baseline, receipt), **reduce_events(timing),
                   trace_sha256=digest(timing))
        runs[name] = row
        if receipt is not None:
            plan = dict(**pre, follow_sha256=replay.FOLLOW, wake_sha256=replay.WAKE)
            require(probe.canonical(probe.read_report(path / "wake.json")) == probe.canonical(plan)
                    and baseline == (path / "wake.log").read_bytes(), "wrong follow-up")
            wake.append((path / "wake.txt").read_bytes())
            silent.append(row)
    return dict(scope=scope(), runs=runs, wake=count_wake.reduce_wake(wake, silent))


def vi_check(run, high, silent):
    primer, leg = run["vi"]
    previous = None
    for rows, limit in ((primer, run["primer_steps"]), (leg, run["steps"])):
        require(rows[0][0] == 0 and rows[-1][0] == limit-1, "wrong VI leg bounds")
        last = -1
        for r in rows:
            require(len(r) == 16 and all(type(v) is int and v >= 0 for v in r)
                    and last < r[0] and r[1] < r[2] and r[3] in (0, 8) and r[4] in (0, 8)
                    and r[6]-r[5] in (0, 1), "invalid VI event")
            if previous is not None:
                require(previous[2] <= r[1] and previous[4:13:2] == r[3:12:2], "broken VI history")
            if r[5] != r[6]:
                require(r[4] == 8 and r[8] == r[14] == 2 and r[10] == 525, "wrong VI edge")
            last, previous = r[0], r
    require(primer[-1][2] == leg[0][1], "wrong retained clock")
    windows = [Window(*w) for w in run["windows"]]
    for idx, w in enumerate(windows):
        step = w.step+4+probe.GAPS[(idx%24)//4]
        require(step < run["steps"] and w.pending_vi == next(e[4] for e in reversed(leg) if e[0] <= step),
                "MI.VI inconsistent with event trace")
    reads = [w.read & 8 for w in windows[1::4]]
    require(reads == [8 if high else 0]*24, "MI.VI bit prediction failed")
    if silent:
        require(len(leg) == len(primer) == 2 and all(r[3:13] == [0]*10 for r in leg+primer),
                "unexpected silent scanout")
        return {}
    clear, = [r for r in leg if r[3:5] == [8, 0]]
    edge = next(r for r in leg if r[0] > clear[0] and r[5] != r[6])
    first = windows[1].cycle + 4
    require(clear[2] < first and ((edge[2] < first) if high else (first < edge[1])),
            "VI ordering prediction failed")
    return dict(clear_line=clear[14], clear_end=clear[2], edge_end=edge[2], first_read=first)


def validate_run(run, kind, observer, fixed):
    for field in ("log_sha256", "trace_sha256"):
        require(re.fullmatch("[0-9a-f]{64}", run[field]), "bad evidence hash")
    require(all(type(run[k]) is int and 0 < run[k] <= probe.run.LIMIT
                for k in ("steps", "primer_steps")), "bad horizon")
    check_windows(run["windows"])
    result = predictions.decode(run["aux"])
    for t, w in zip(result["trials"], run["windows"], strict=True):
        require((t["count"], t["read"]) == tuple(w[7:9]), "trial packet disagrees with trace")
    timing = vi_check(run, kind == "stub" and observer == "normal", observer == "silent")
    verdict = predictions.compare(result, fixed[observer]["wait_first"])
    return dict(vi=timing, raw_misses=verdict["unresolved_trials"], primary=verdict["unresolved_primary"],
                half=[run["windows"][k][2] for k in (33, 34)],
                count=[result["trials"][k]["count"] for k in (33, 34)],
                interactions=[result["contrasts"][k]["interaction"] for k in (5, 6, 7, 14)])


def score(data):
    require(probe.canonical(data["scope"]) == probe.canonical(scope()), "changed scope")
    fixed, rows, silent = predictions.frozen(), {}, []
    for label in replay.BATCHES:
        for kind in replay.ROM:
            for observer in predictions.OBSERVERS:
                name = f"{label}-{kind}-{observer}"
                require(name in data["runs"], "missing replay")
                run = data["runs"][name]
                rows[name] = validate_run(run, kind, observer, fixed)
                if kind == "elf" and observer == "silent":
                    silent.append(run)
    require(set(data["runs"]) == set(rows), "extra replay")
    require(rows["held-elf-silent"]["primary"] == [5, 6, 7, 14], "held misses changed")
    return dict(rows=rows, wake=count_wake.check_wake(data["wake"], silent),
                unresolved_hardware_per_observer=22, failed_controls=0)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--build", type=Path, nargs=4, metavar=("REPLAYS", "FIRST", "SECOND", "HELD"))
    args = cli.parse_args()
    data = build(args.build[0], args.build[1:]) if args.build else published()
    result = score(data)
    print(json.dumps(data if args.build else result, separators=(",", ":")))
