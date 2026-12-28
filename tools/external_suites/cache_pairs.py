"""Compare complete paired inventories. Existing guest failures remain visible."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import systemtest_matrix as matrix
import timer_grid as grid

DOCS = Path(__file__).resolve().parents[2] / "docs/validation"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def inventory(name):
    with (DOCS / name).open(newline="") as stream:
        return list(csv.DictReader(stream))


def paired_rows(items, expected, key):
    indexed = {r[key]: r for r in items}
    ids = [row[key] for row in expected]
    check(len(indexed) == len(items) == len(ids) and sorted(indexed) == sorted(ids),
          f"missing, extra or duplicate {key}")
    return [(row, indexed[row[key]]) for row in expected]


def external(report, mode):
    check(report["pipeline"] is (mode == "pipeline") and report["strict_timing"] is False,
          "external mode changed")
    check(report["inventory_sha256"] == matrix.digest(DOCS / "external.csv"), "external inventory changed")
    cases = {"I_boot": [], "I_synthetic": []}
    for ref, row in paired_rows(report["results"], inventory("external.csv"), "id"):
        image = row["id"]
        boot = ref["check"] in {"isviewer_systembench", "emux_xlog_and_isviewer"}
        limit = int(ref[mode + "_limit"])
        check((row["rom_sha256"], row.get("ref_png_sha256", ""), row["step_budget"], row["status"]) ==
              (ref["sha256"], ref["png_sha256"], limit, ref[mode + "_status"]), image)
        frame = row.get("frame_sha256", "")
        check((not frame if boot else re.fullmatch("[0-9a-f]{64}", frame))
              and re.fullmatch("[0-9a-f]{64}", row["stdout_sha256"]), image)
        cases["I_boot" if boot else "I_synthetic"].append(
            (image, ref["sha256"], limit, row["status"], row["stdout_sha256"], frame))
    return cases


def pairs(root, runner, manifest):
    meta = json.loads((root / "manifest.json").read_bytes())
    check(meta["runner_sha256"] == runner and meta["manifest_sha256"] == manifest and
          meta["inventory_sha256"] == matrix.digest(DOCS / "runner-pairs.csv") and
          meta["domain"] == "I_synthetic" and meta["pipeline"] is False and
          meta["memory_bytes"] == 8 << 20 and meta["controller"] == "neutral, no updates" and
          meta["reset"] == "NTSC post-IPL3" and meta["timing"] == "UNPINNED", "runner-pairs identity")
    items = [json.loads(line) for line in (root / "results.jsonl").read_text().splitlines()]
    for ref, row in paired_rows(items, inventory("runner-pairs.csv"), "image"):
        wanted = {k: ref[k] for k in ("stdout_sha256", "frame_sha256", "steps", "halt")}
        check(row["status"] == "matched" and row["changed"] == [] and row["actual"] == wanted and
              row["sha256"] == ref["sha256"] and row["step_budget"] == int(ref["step_budget"]), ref["image"])
        yield (ref["image"], row["sha256"], row["step_budget"], "PASS", wanted["stdout_sha256"],
               wanted["frame_sha256"])


def cold_boot(meta):
    return (meta["domain"] == "I_boot" and meta["reset"] == "cold IPL3" and
            meta["memory_bytes"] == 8 << 20 and meta["controllers"] == "none" and
            meta["timing"] == "UNPINNED")


def systemtests(root, runner):
    references = inventory("systemtest.csv")
    expected = {r["image"]: r for r in references}
    check(len(expected) == len(references), "duplicate systemtest reference")
    for group, names in matrix.GROUPS.items():
        if group == "everything":
            continue
        summary = json.loads((root / group / "summary.json").read_bytes())
        check(summary["runner_sha256"] == runner and summary["pipeline"] is True and
              cold_boot(summary) and set(summary["results"]) == set(names), group)
        for name in names:
            ref = expected.pop(name)
            log = (root / group / (name + ".log")).read_bytes()
            result = matrix.outcome(name, log.decode())
            _, limit, _, digest = matrix.IMAGES[name]
            check(sum(c["total"] for c in result["counts"].values()) == int(ref["tests"]), name)
            check(summary["results"][name] == dict(rom_sha256=digest, max_steps=limit, **result), name)
            check((digest, limit, result["steps"], result["failed_lines"]) ==
                  (ref["sha256"], int(ref["limit"]), int(ref["steps"]), int(ref["failed"])), name)
            yield (name, digest, limit, result["status"], sha256(log).hexdigest(), "")
    check(not expected, "unmatched systemtest images")


def timer(root, runner):
    meta = json.loads((root / "manifest.json").read_bytes())
    check(meta["runner_sha256"] == runner and meta["source_sha256"] == grid.IMAGE and
          meta["max_steps"] == 5_000_000 and cold_boot(meta) and
          meta["timer_trace"] is False, "timer grid identity")
    refs = [r for r in inventory("timer-boundary.csv") if int(r["limit"]) == meta["max_steps"]]
    items = [json.loads(line) for line in (root / "points.jsonl").read_text().splitlines()]
    for ref, row in paired_rows(items, refs, "sha256"):
        verdict = grid.evaluate(row["log"], int(ref["offset"]), meta["max_steps"])
        check(row == dict(offset=int(ref["offset"]), mode=int(ref["mode"]), sha256=ref["sha256"],
                          log=row["log"], **verdict), ref["sha256"])
        check(all(str(row.get(k, "")) == v for k, v in ref.items() if k != "limit"), ref["sha256"])
        yield (f"{row['offset']}/{row['mode']}", row["sha256"], meta["max_steps"],
               row["status"].upper(), sha256(row["log"].encode()).hexdigest(), "")


def collect(root):
    result = {}
    ids = set()
    for mode in ("default", "pipeline"):
        report = json.loads((root / (mode + ".json")).read_bytes())
        ids.add((report["rom_runner_sha256"], report["nemu_runner_sha256"], report["manifest_sha256"]))
        for domain, rows in external(report, mode).items():
            result["external.csv", mode, domain] = rows
    check(len(ids) == 1, "changed runners or manifest across modes")
    rom, nemu, manifest = ids.pop()
    check(all(re.fullmatch("[0-9a-f]{64}", s) for s in (rom, nemu, manifest)), "invalid run digests")
    result["runner-pairs.csv", "default", "I_synthetic"] = list(pairs(root / "pairs", rom, manifest))
    result["systemtest.csv", "pipeline", "I_boot"] = list(systemtests(root / "matrix", nemu))
    result["timer-boundary.csv", "pipeline", "I_boot"] = list(timer(root / "matrix/grid", nemu))
    return manifest, result


def compare(before, after, stream):
    check(before.resolve() != after.resolve(), "need two distinct run directories")
    first, second = collect(before), collect(after)
    check(first == second, "inputs, horizons, outcomes or output hashes differ")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["inventory", "mode", "domain", "cases", "frames", "failed_cases",
                     "timer_budget_stops", "sum_step_limits", "shared_sha256"])
    for key, rows in first[1].items():
        data = json.dumps(sorted(rows), separators=(",", ":")).encode()
        writer.writerow([*key, len(rows), sum(bool(r[5]) for r in rows),
                         sum(r[3] == "FAIL" for r in rows), sum(r[3] == "BUDGET" for r in rows),
                         sum(r[2] for r in rows), sha256(data).hexdigest()])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    compare(args.before, args.after, sys.stdout)
