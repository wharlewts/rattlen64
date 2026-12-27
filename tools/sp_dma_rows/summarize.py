"""Score the three frozen DMA arms, retaining all Window 49 and 54 observations."""
import argparse
import csv
import json
import re
import sys
from hashlib import sha256
from pathlib import Path

from stage_rows import HERE, MODES
import compare as baseline
from compare import require

PINS = json.loads((HERE / "replay.json").read_text())
ALTS = tuple(mode + "_paired" for mode in MODES)
ARMS = ("fifo", *MODES, *ALTS)
EXTRA = ("check0", "check24", "check48", "check80")


def load_trial(root, mode, profile, seen):
    path = root / (mode + "-pipeline") / profile
    ev = json.loads((path / "evidence.json").read_text())
    digest = ev.pop("evidence_sha256")
    encoded = json.dumps(ev, sort_keys=True, separators=(",", ":")).encode()
    require(digest == sha256(encoded).hexdigest(), f"bad trial seal {path}")
    for key in ("records.jsonl", "manifest.json", "block.bin", "run_report.json", "runner.log"):
        require(sha256((path / key).read_bytes()).hexdigest() == ev["artifacts"][key],
                f"artifact mismatch {path}/{key}")
    scope = dict(profile=profile, backend="emulator", mode="pipeline", reset="warm",
                 controller_inputs="none", memory_bytes=8388608, i_boot="I_boot:ipl3_warm_8mb",
                 runner=PINS["runners"][mode], rom_sha256=PINS["roms"][profile],
                 bounds=dict(steps=50000000, seconds=120, primer_steps=50000000),
                 status="pass", observation_count=108, unresolved_count=0)
    require(all(ev[key] == value for key, value in scope.items()), f"scope drift {path}")
    manifest = json.loads((path / "manifest.json").read_text())
    report = json.loads((path / "run_report.json").read_text())
    for key in ("nonce", "rom_sha256", "reset", "memory_bytes"):
        require(ev[key] == manifest[key] == report[key], f"invalid {key} in {path}")
    require(ev["input_sha256"] == manifest["input_sha256"] == report["remote_input_sha256"]
            and report["runner_sha256"] == ev["runner"] and report["stop_reason"] == "emux_exit",
            f"invalid run {path}")
    require(ev["nonce"] not in seen, f"nonce reused in fresh trial {path}")
    seen.add(ev["nonce"])
    submitted = 12 if profile in baseline.CONTROLS else 24
    pattern = (f"SP_TRIAL mode={mode} pipeline=true submitted={submitted} "
               f"completed={submitted} rejected=0 polls=([1-9][0-9]*)")
    require(re.fullmatch(pattern, (path / "ssh.stderr.log").read_text().strip()),
            f"unexpected counters {path}")
    return baseline.read_rows(path), ev["nonce"]


def compare_profile(root, fifo, profile, samples, seen):
    reference = baseline.read_rows(fifo)
    report = json.loads((fifo / "run_report.json").read_text())
    require(report["runner_sha256"] == PINS["fifo"] and report["mode"] == "pipeline"
            and report["rom_sha256"] == PINS["roms"][profile] and report["verdict"] == "pass"
            and report["reset"] == "warm", f"invalid frozen reference {profile}")
    times = {"fifo": baseline.compared(reference, reference, report["nonce"], False)}
    for arm in MODES:
        fresh, nonce = load_trial(root, arm, profile, seen)
        times[arm] = baseline.compared(fresh, reference, nonce, True)
        # Secondary diagnostic replay reuses the exact archived *emulator*
        # input. This is not another independent hardware measurement.
        paired = json.loads((root / "exact" / profile / (arm + ".json")).read_text())
        times[arm + "_paired"] = baseline.compared(paired, reference, report["nonce"], True)
    require(len(samples) == 12, "incomplete matrix")
    for i, sample in enumerate(samples):
        old = reference[i * 9 + 2]
        require(int(sample["id"]) == old["id"] and sample["transfer"] + "::polls_count" == old["name"],
                f"reference order {profile}")
        result = {k: sample[k] for k in ("profile", "id", "transfer")}
        before = "fifo-deferred" if profile in EXTRA else "deferred-pipeline"
        for j, field in enumerate(("polls", "count")):
            for tick in ("1", "2", "3"):
                result[tick + "_" + field] = int(sample[tick + "_" + field])
            require(int(sample[before + "_" + field]) == times["fifo"][i][j], "frozen timing drift")
            for arm in ARMS:
                result[arm + "_" + field] = times[arm][i][j]
        yield result


def collect(root, captures, previous, table54):
    require(sha256(table54.read_bytes()).hexdigest() == PINS["hardware54"], "wrong W54 table")
    data = baseline.published() + list(csv.DictReader(table54.read_text().splitlines()))
    seen = set()
    for profile in (*baseline.PROFILES, *EXTRA):
        fifo = captures / (profile + "-fifo-deferred") if profile in EXTRA else previous / profile
        group = [row for row in data if row["profile"] == profile]
        yield from compare_profile(root, fifo, profile, group, seen)


def published():
    data = (HERE / "results.csv").read_bytes()
    require(sha256(data).hexdigest() == PINS["results"], "result drift")
    rows = list(csv.DictReader(data.decode().splitlines()))
    keys = [(row["profile"], int(row["id"])) for row in rows]
    expected = [(p, i) for p in (*baseline.PROFILES, *EXTRA) for i in range(3200, 3212)]
    require(keys == expected, "incomplete or misordered result table")
    for row in rows:
        for field in row.keys() - {"profile", "transfer"}:
            row[field] = int(row[field])
    return rows


def score(rows):
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("window", "group", "model", "samples", "poll_hits", "count_hits", "joint_hits",
                     "poll_mae", "count_mae", "count_max_error"))
    for window, profiles in ((49, baseline.PROFILES), (54, EXTRA)):
        subset = [r for r in rows if r["profile"] in profiles]
        active = [r for r in subset if r["profile"] not in baseline.CONTROLS]
        groups = {"all": subset, "controls": [r for r in subset if r["profile"] in baseline.CONTROLS],
                  "active": active, "staggered": [r for r in subset if r["profile"].startswith("wait")]}
        for direction in ("read", "write"):
            groups[direction] = [r for r in active if r["transfer"].endswith("_" + direction)]
        for group, samples in groups.items():
            if samples:
                for arm in ARMS:
                    writer.writerow([window, group, arm, *baseline.score(samples, arm)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", type=Path, nargs=5,
                        metavar=("TRIALS", "CAPTURES", "W49_FIFO", "W54_CSV", "OUTPUT"))
    args = parser.parse_args()
    if args.collect:
        *inputs, destination = args.collect
        rows = list(collect(*inputs))
        with destination.open("x", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    else:
        rows = published()
    score(rows)
