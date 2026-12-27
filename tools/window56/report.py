"""Compare strict Window 56 reports without publishing raw logs or paths."""

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

PIN = "833b056e6add11e75c4d20c7918f63696fc0dd1bc9452e36da9da7d4ab0ace97"
GAINS = {
    "peterlemon_extra/RSPCP2" + n for n in ("VACC", "VSAC", "VEXTN", "VEXTQ", "VEXTT")
}
TIMING = {"peterlemon/CP1TIMINGNTSC": 40, "peterlemon/CPUTIMINGNTSC": 42}


def subset(inventory, kind):
    raw = inventory.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise ValueError("use the pre-experiment inventory from b1ce5af")
    lines = raw.decode().splitlines(keepends=True)
    selected = [lines[0]]
    for line in lines[1:]:
        name = line.partition(",")[0]
        peter = name.startswith(("peterlemon/", "peterlemon_extra/"))
        if {
            "baseline": peter,
            "operand": peter,
            "extra": not peter,
            "start": True,
            "fraction": name in TIMING,
        }[kind]:
            selected.append(line)
    return list(csv.DictReader(selected)), hashlib.sha256(
        "".join(selected).encode()
    ).hexdigest()


def load(path, inventory, kind, pipeline):
    rows, digest = subset(inventory, kind)
    report = json.loads(path.read_bytes())
    data = {r["id"]: r for r in report["results"]}
    if (
        report["pipeline"] is not pipeline
        or report["strict_timing"] is not False
        or report["inventory_sha256"] != digest
        or len(data) != len(report["results"])
        or len(data) != len(rows)
        or len(data) != report["total"]
    ):
        raise ValueError(f"inconsistent run {path}")
    mode = "pipeline" if pipeline else "default"
    for row in rows:
        name = row["id"]
        r = data[name]
        status = row[mode + "_status"]
        if not pipeline and kind in {"operand", "start"} and name in GAINS:
            status = "PASS"
        if (
            r["rom_sha256"] != row["sha256"]
            or (r.get("ref_png_sha256") or "") != row["png_sha256"]
            or r["step_budget"] != int(row[mode + "_limit"])
            or r["status"] != status
        ):
            raise ValueError(f"unexpected result for {name} in {path}")
        del r["elapsed_s"]
    passed = sum(row["status"] == "PASS" for row in data.values())
    if (report["total_pass"], report["total_fail"]) != (passed, len(rows) - passed):
        raise ValueError("incorrect summary counters")
    keys = ["rom_runner_sha256", "manifest_sha256"]
    if kind in {"extra", "start"}:
        keys.append("nemu_runner_sha256")
    for key in keys:
        if not re.fullmatch("[0-9a-f]{64}", report[key]):
            raise ValueError(f"invalid {key}")
    return report, data


def timing(base, trial):
    out = {}
    for name, size in TIMING.items():
        old = base[name]["timing_counts"]
        new = trial[name]["timing_counts"]
        if len(old) != size or len({r["op"] for r in old}) != size:
            raise ValueError("unexpected timing row count")
        changes = []
        for a, b in zip(old, new, strict=True):
            if (
                a["op"] != b["op"]
                or a["target"] != b["target"]
                or any(row["actual"] - row["target"] != row["delta"] for row in (a, b))
            ):
                raise ValueError("timing row mismatch")
            changes.append(abs(b["delta"]) - abs(a["delta"]))
        out[name] = {
            "worse": sum(x > 0 for x in changes),
            "min": min(changes),
            "max": max(changes),
            "absolute_totals": [
                sum(abs(r["delta"]) for r in values) for values in (old, new)
            ],
        }
    return out


def compare(base, history, extra, startup, pipeline):
    if (
        base.keys() != history.keys()
        or base.keys() & extra.keys()
        or (startup is None and not pipeline)
        or (startup is not None and startup.keys() != base.keys() | extra.keys())
    ):
        raise ValueError("inventory mismatch")
    changed = {key for key, row in base.items() if row != history[key]}
    if changed != (set() if pipeline else GAINS):
        raise ValueError(f"unexpected runner-only changes: {sorted(changed)}")
    for key in changed:
        if (
            history[key]["detail"] != "PASS=8/8 FAIL=0"
            or history[key]["fb_crc32"] == base[key]["fb_crc32"]
        ):
            raise ValueError("unexpected vector rows")
    if startup is None:
        return {
            "gains": sorted(changed),
            "pass": None,
            "startup": "no per-image report",
        }
    for key, row in (history | extra).items():
        if row != startup[key]:
            raise ValueError(f"startup mismatch: {key}")
    return {
        "gains": sorted(changed),
        "pass": sum(r["status"] == "PASS" for r in startup.values()),
    }


def run(folder, inventory, archived=False):
    results = {}
    manifests = set()
    runners = {}
    for pipeline in (False, True):
        inputs = {}
        for kind in ("baseline", "extra", "operand", "start", "fraction"):
            if archived and pipeline and kind == "start":
                inputs[kind] = None
                continue
            if kind == "fraction" and not pipeline:
                continue
            suffix = "--pipeline" if pipeline and kind != "fraction" else ""
            report, inputs[kind] = load(
                folder / f"{kind}{suffix}.json", inventory, kind, pipeline
            )
            manifests.add(report["manifest_sha256"])
            # PeterLemon always uses rom_runner. An unused NEMU binary can appear during builds.
            nemu = report["nemu_runner_sha256"] if kind in {"extra", "start"} else None
            pair = (report["rom_runner_sha256"], nemu)
            if runners.setdefault(kind, pair) != pair:
                raise ValueError("runner changed between modes")
        results["pipeline" if pipeline else "default"] = compare(
            inputs["baseline"],
            inputs["operand"],
            inputs["extra"],
            inputs["start"],
            pipeline,
        )
        if pipeline:
            results["fraction"] = timing(inputs["baseline"], inputs["fraction"])
    if len(manifests) != 1 or runners["baseline"][0] != runners["extra"][0]:
        raise ValueError("baseline inputs changed")
    if len({runners[k][0] for k in ("baseline", "operand", "fraction", "start")}) != 4:
        raise ValueError("distinct experimental runners required")
    results["runners"] = runners
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("inventory", type=Path)
    parser.add_argument(
        "--archived",
        action="store_true",
        help="Reproduce the retained eight reports. No startup pipeline comparison.",
    )
    args = parser.parse_args()
    print(json.dumps(run(args.folder, args.inventory, args.archived), indent=2))
