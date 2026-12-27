"""Compare a frozen warm SP probe matrix, retaining all three hardware replicates."""
import argparse
import csv
import json
import io
import re
from hashlib import sha256
from pathlib import Path
from statistics import mean
import sys

RUNS = ("deferred-default", "off-pipeline", "mmio-pipeline", "deferred-pipeline")
PROFILES = ("dma48", "dma52", "dma32", "dma49", "wait0", "wait8", "wait16", "wait32", "wait64")
CONTROLS = frozenset(("dma48", "dma52"))
# SHA-256 of the data-only matrix regenerated from the validated capture seals.
HERE = Path(__file__).resolve().parent
MATRIX = "fdce212cba1a6a31c1446217c311c0eb6e90a46c3d0ce385aab5e4e756b94c49"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_evidence(path, run, profile, seen):
    variant, mode = run.split("-")
    evidence = json.loads((path / "evidence.json").read_text())
    checksum = evidence.pop("evidence_sha256")
    data = json.dumps(evidence, sort_keys=True, separators=(",", ":")).encode()
    require(sha256(data).hexdigest() == checksum, f"seal mismatch in {path}")
    for name in ("manifest.json", "run_report.json", "block.bin", "records.jsonl", "runner.log"):
        digest = sha256((path / name).read_bytes()).hexdigest()
        require(evidence["artifacts"][name] == digest, f"changed {name} in {path}")
    required = dict(backend="emulator", status="pass", profile=profile, reset="warm",
                    i_boot="I_boot:ipl3_warm_8mb", controller_inputs="none",
                    mode=mode, memory_bytes=8388608, observation_count=108, unresolved_count=0)
    require(all(evidence[k] == v for k, v in required.items()), f"wrong scope in {path}")
    require(evidence["bounds"] == dict(steps=50000000, seconds=120, primer_steps=50000000),
            f"wrong budget in {path}")
    manifest = json.loads((path / "manifest.json").read_text())
    report = json.loads((path / "run_report.json").read_text())
    for key in ("nonce", "rom_sha256", "input_sha256", "reset", "memory_bytes"):
        field = "remote_input_sha256" if key == "input_sha256" else key
        require(manifest[key] == evidence[key] == report[field], f"{key} mismatch in {path}")
    require(report["runner_sha256"] == evidence["runner"] and report["mode"] == mode
            and report["verdict"] == "pass" and report["stop_reason"] == "emux_exit",
            f"invalid runner result in {path}")
    require(evidence["nonce"] not in seen, f"reused nonce in {path}")
    seen.add(evidence["nonce"])
    # Entry count includes 12 boot submissions before the active/control packets.
    expected = 0
    if run == "deferred-pipeline":
        expected = 12 if profile in CONTROLS else 24
    pipeline = str(mode == "pipeline").lower()
    pattern = (f"SP_TRIAL mode={variant} pipeline={pipeline} submitted={expected} "
               f"completed={expected} rejected=0 polls=([0-9]+)")
    trace = re.fullmatch(pattern, (path / "ssh.stderr.log").read_text().strip())
    require(trace and (int(trace.group(1)) > 0) == (mode == "pipeline" and variant != "off"),
            f"unexpected backend counters in {path}")
    return evidence


def compared(records, reference, nonce, active):
    """Reject drops, permutations, assertion drift and non-timing changes."""
    require(len(records) == len(reference) == 108, "expected twelve complete nine-field packets")
    timings = []
    for i, (got, ref) in enumerate(zip(records, reference, strict=True)):
        require(got["nonce"] == nonce and not got["failed"] and not ref["failed"],
                f"invalid record {i}")
        require((got["seq"], got["id"], got["index"]) == (i + 1, 3200 + i // 9, i % 9),
                f"wrong order at record {i}")
        skip = {"nonce"}
        if i % 9 == 2:
            require(got["name"].endswith("::polls_count"), "invalid timing field")
            require(1 <= got["aux"] <= 65536, "invalid poll count")
            timings.append((got["aux"], got["detail"]))
            if active:
                skip.update(("aux", "detail"))
        require(got.keys() == ref.keys() and all(got[k] == ref[k] for k in got.keys() - skip),
                f"unexpected transition at {got['name']}")
    return timings


def read_rows(path):
    return list(map(json.loads, (path / "records.jsonl").read_text().splitlines()))


def load_matrix(table, baseline, trials):
    require(sha256(table.read_bytes()).hexdigest() == MATRIX, "unknown capture matrix")
    rows = list(csv.DictReader(table.read_text().splitlines()))
    seen = set()
    binaries = {}
    roms = {}
    for profile in PROFILES:
        subset = [r for r in rows if r["profile"] == profile]
        require(len(subset) == 12, f"wrong packet count in {profile}")
        for run in RUNS:
            variant, mode = run.split("-")
            path = trials / run / profile
            ref = baseline / f"{profile}-{mode}"
            ev = check_evidence(path, run, profile, seen)
            require(binaries.setdefault(variant, ev["runner"]) == ev["runner"],
                    f"mixed builds for {variant}")
            digest = json.loads((ref / "manifest.json").read_text())["rom_sha256"]
            require(roms.setdefault(profile, digest) == digest == ev["rom_sha256"], "ROM drift")
            old = read_rows(ref)
            timings = compared(read_rows(path), old, ev["nonce"],
                               run in ("mmio-pipeline", "deferred-pipeline"))
            for row, before, (polls, count) in zip(subset, old[2::9], timings, strict=True):
                require(before["id"] == int(row["id"])
                        and before["name"] == row["transfer"] + "::polls_count"
                        and before["aux"] == int(row[mode + "_polls"])
                        and before["detail"] == int(row[mode + "_count"]), "reference drift")
                row[run + "_polls"] = polls
                row[run + "_count"] = count
    require(len(set(binaries.values())) == 3, "runner variants must be distinct")
    pins = json.loads((HERE / "replay.json").read_text())
    require(roms == pins["roms"], "different probe images")
    return rows, binaries, roms


def published():
    """Recompute metrics from data-only results without access to ROMs."""
    pins = json.loads((HERE / "replay.json").read_text())
    data = (HERE / "results.csv").read_bytes()
    require(sha256(data).hexdigest() == pins["results"], "result digest mismatch")
    rows = list(csv.DictReader(data.decode().splitlines()))
    table = io.StringIO()
    source = [k for k in rows[0] if not k.startswith(RUNS)]
    out = csv.DictWriter(table, fieldnames=source, extrasaction="ignore", lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
    require(sha256(table.getvalue().encode()).hexdigest() == MATRIX, "capture matrix drift")
    for row in rows:
        for run in RUNS:
            for field in ("polls", "count"):
                key = run + "_" + field
                row[key] = int(row[key])
    return rows


def score(rows, run):
    errors = []
    for row in rows:
        for sample in ("1", "2", "3"):
            polls = row[run + "_polls"] - int(row[sample + "_polls"])
            count = row[run + "_count"] - int(row[sample + "_count"])
            errors.append((polls, count))
    return [len(errors), sum(p == 0 for p, _ in errors), sum(c == 0 for _, c in errors),
            sum(p == c == 0 for p, c in errors), f"{mean(abs(p) for p, _ in errors):.3f}",
            f"{mean(abs(c) for _, c in errors):.3f}", max(abs(c) for _, c in errors)]


def summarize(rows, output):
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(("run", "group", "samples", "poll_hits", "count_hits",
                     "joint_hits", "poll_mae", "count_mae", "count_max_error"))
    groups = dict(all=PROFILES, controls=CONTROLS, active=set(PROFILES) - CONTROLS,
                  immediate=("dma32", "dma49"), staggered=PROFILES[4:])
    groups.update((p, (p,)) for p in PROFILES)
    for run in RUNS:
        for label, names in groups.items():
            group = [row for row in rows if row["profile"] in names]
            writer.writerow([run, label, *score(group, run)])


if __name__ == "__main__":
    if len(sys.argv) == 1:
        summarize(published(), sys.stdout)
        sys.exit(0)
    parser = argparse.ArgumentParser(description=__doc__,
                                     epilog="Run with no arguments to rescore the published data.")
    parser.add_argument("table", type=Path)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("trials", type=Path)
    parser.add_argument("--detail", type=Path)
    parser.add_argument("--hashes", type=Path)
    args = parser.parse_args()
    rows, binaries, roms = load_matrix(args.table, args.baseline, args.trials)
    if args.detail:
        with args.detail.open("w", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    if args.hashes:
        args.hashes.write_text(json.dumps(dict(matrix=MATRIX, binaries=binaries, roms=roms),
                                          indent=2, sort_keys=True) + "\n")
    summarize(rows, sys.stdout)
