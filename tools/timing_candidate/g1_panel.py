"""Generate or verify the G1 directed timing panel on one patched crates tree."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path

from frame_panel import mutate, plan as historical


# Freeze executable edits independently of proof-only shifts in line numbers.
EDITS_SHA256 = "468796ea3e855ad0ed1219593513479656b16500c8d0144c4a6e8872ecf694cc"


def fingerprint(edits):
    content = [{k: v for k, v in row.items() if k != "line"} for row in edits]
    return sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()


def plan(root):
    manifest = historical(root)
    edits = manifest["mutants"]
    path = Path("n64/src/pipeline.rt")
    lines = (root / path).read_text().splitlines(keepends=True)
    for number, clock, bias in ((12, "m", 8), (13, "p", 5)):
        function = f"ceil_{clock}clk"
        start = lines.index(f"fn {function}(t: u64) -> u64\n")
        body = lines.index("{\n", start)
        end = lines.index("}\n", body)
        i, = range(body + 1, end)
        before = lines[i]
        after = before.replace(f"wrapping_add({bias})", "wrapping_add(0)")
        edits.append(dict(id=f"timing-{number:02}", crate="n64", function=function,
                          file=str(path), annotated=True, line=i+1, before=before, after=after))
    distinct = {(m["file"], m["line"], m["after"]) for m in edits if m["before"] != m["after"]}
    if len(distinct) != 13 or fingerprint(edits) != EDITS_SHA256:
        raise ValueError("different directed edit panel")
    workers = {m["id"]: mutate.digest(root, m) for m in edits}
    if len(set(workers.values()) | {manifest["crates_sha256"]}) != 14:
        raise ValueError("duplicate or unchanged executable mutation")
    return dict(manifest, worker_sha256=workers)


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate field")
    return result


def check(manifest, raw_plan, lines):
    reported = json.loads(raw_plan, object_pairs_hook=unique)
    if json.dumps(manifest, sort_keys=True) != json.dumps(reported, sort_keys=True):
        raise ValueError("different timing source or edit plan")
    rows = mutate.checked_results(manifest, lines, plan_sha256=sha256(raw_plan).hexdigest())
    check_positive(manifest["mutants"], rows)


def check_positive(edits, rows):
    for row in rows.values():
        if set(row) != {"id", "own", "verdict", "binding"}:
            raise ValueError("unexpected result fields")
        own = row["own"]
        if (set(own) != {"rc", "seconds", "errors", "goals"}
                or type(own["seconds"]) not in (int, float)
                or not math.isfinite(own["seconds"]) or own["seconds"] < 0
                or type(own["rc"]) is not int
                or any(type(own[key]) is not list or not all(isinstance(v, str) for v in own[key])
                       for key in ("errors", "goals"))):
            raise ValueError("malformed timing proof job")
    for key in ("base-history", "base-n64"):
        row = rows[key]
        own = row["own"]
        if row["verdict"] != "survived" or own["errors"] or own["goals"]:
            raise ValueError(f"{key} control failed")
    for edit in edits:
        key = edit["id"]
        row = rows[key]
        own = row["own"]
        name = Path(edit["file"]).stem + "-" + edit["function"]
        expected = [f"error: `{name}` has goals that its tactic doesn't prove",
                    "error: the theorem of `rattlen64_n64` failed, so nothing is proved"]
        if (row["verdict"] != "killed" or own["rc"] != 101 or own["errors"] != expected
                or not own["goals"] or not all(g == name + "-returns" or
                    g.startswith(name + "-returns-") for g in own["goals"])):
            raise ValueError(f"missing target theorem rejection for {key}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("crates", type=Path)
    cli.add_argument("--check", nargs=2, type=Path, metavar=("PLAN", "RESULTS"))
    args = cli.parse_args()
    manifest = plan(args.crates)
    if args.check:
        source, results = args.check
        check(manifest, source.read_bytes(),
              results.read_text().splitlines())
        print("13 directed rejections and two clean controls", manifest["crates_sha256"])
    else:
        print(json.dumps(manifest, indent=1))
