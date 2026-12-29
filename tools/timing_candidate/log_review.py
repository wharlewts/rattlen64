"""Reduce paired model logs locally, or validate the published summary without private inputs."""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tests/hw_probes"))
import run

LEDGER = HERE / "matched-jobs.csv"
REVIEW = HERE / "log-review.json"
HASH = "1b887f5e3839b05a2244c6bddb2725f25665df68b5b1689783c6351ac0e1c262"
VERSIONS = {
    "framed": ("6a5b1cf839c22b1a1b589bcdd762033ff8c738db",
               "2b3043a567ac179f032ecf81475ede18cc7fb22f2e55daced96bfbf965244f0c",
               "fb20caf429eef62a07c090b77d23b9f78044600a66f892438c0122732d03a471"),
    "drain": ("d6d4f59fc250198e6d381fca82d4cd5a3b843395",
              "940b92e662cdc8e1181c6d3a8e075fd7cba90330bc52eed03a27cf1a24fa0b5e",
              "e56982c0cf5a057ef2e5a97db82effaaf2b2e3a442971d18ff323352c19cb9e4"),
}
FIELDS = ("primer_delta", "steps_delta", "overlap_rows", "wait_rows", "overlap_errors",
          "wait_errors", "fixed", "introduced", "different_wrong", "overlap_first", "wait_first")
DP = {"next_progress", "next_terminal", "next_earlyack", "next_flush"}
AI = {"next_paused", "next_zero"}
IP2 = {"next_" + suffix for suffix in ("cross", "edges", "fine", "gap", "ip", "offsets", "order",
                                      "phase", "post", "predict", "repeat", "sled", "sp", "swap")}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def ledger():
    require(sha256(LEDGER.read_bytes()).hexdigest() == HASH, "different job ledger")
    with LEDGER.open() as f:
        rows = list(csv.DictReader(f))
    jobs = {row["job"]: row for row in rows}
    require(len(jobs) == len(rows) == 336, "bad job inventory")
    return jobs


def profile(key):
    return "next_" + key.split("next_", 1)[1].rsplit("-", 1)[0].removesuffix("-silent")


def inventory(path, jobs, ref):
    require((path / "ref").read_text().strip() == ref, "wrong build reference")
    lines = [(path / "pilot").read_text().splitlines()[0],
             *(path / "jobs").read_text().replace("}{", "}\n{").splitlines()]
    results = [json.loads(s) for s in lines if s.startswith("{")]
    counts = {r["id"]: r["count"] for r in results}
    inputs = json.loads((path / "inputs").read_bytes())
    require(len(results) == len(jobs) and all(r["ref"] == ref for r in results)
            and jobs.keys() == counts.keys() == inputs.keys() == {p.name for p in (path / "replayed").iterdir()}
            and len(set(inputs.values())) == len(jobs), "missing, duplicate or unexpected job")
    return counts, inputs


def session(path, job, version, count, token, *, runners=None):
    key = job["job"]
    group = profile(key)
    silent, warm = key.endswith(("-silent-default", "-silent-pipeline")), key.startswith("obs-")
    name = group + ("-silent" if silent else "")
    pipeline = key.endswith("-pipeline")
    folder = path / "replayed" / key
    raw = (folder / (name + ".log")).read_bytes()
    meta = json.loads((folder / (name + ".json")).read_bytes())
    require(sha256(raw).hexdigest() == job[version+"_sha256"], "different log")
    expected = dict(profile=name, pipeline=pipeline, nonce=f"{token:016x}", domain="I_boot",
                    reset="warm" if warm else "cold", memory_bytes=8 << 20,
                    controllers="neutral channel 0, no Pak" if group in run.SI_PROFILES else "none",
                    discovery=warm, max_steps=run.LIMIT, runner_sha256=(VERSIONS[version][1:] if runners is None else runners)[warm],
                    rom_sha256=job["image"])
    require(raw.startswith(b"RATTLEN64_PIPELINE enabled\n") == pipeline, "wrong timing mode")
    result = "pass"
    try:
        steps, rows = run._decode_session(group, token, raw, warm, silent, warm)
    except run.FailedObservation as exc:
        require(not warm, "unexpected assertion in discovery")
        # The decoder has checked the complete prefix, final failing word and checkpoints.
        blob = bytes.fromhex(b"".join(x[5:] for x in raw.splitlines() if x.startswith(b"N64P ")).decode())
        rows = [struct.unpack_from(">8I", blob, 48 + 40*i) for i in range(exc.sequence)]
        steps = int(re.search(rb"NEMU64_DONE reason=emux_exit steps=(\d+)", raw)[1])
        result = "run.FailedObservation"
    if warm and any(row[6] != row[7] for row in rows):
        result = "ValueError"
    fail = folder / "failure"
    require(result == job[version+"_result"] and (count == -1) == fail.exists() == (result != "pass"),
            "unexpected job result")
    if result == "pass":
        require(count == len(rows) > 0, "wrong receipt count")
        expected.update(steps=steps, records=list(map(list, rows)))
    else:
        require(fail.read_text().splitlines()[-1].startswith(result + ":"), "wrong failure class")
    require(meta == expected, "unexpected job metadata")
    primer = int(re.search(rb"RATTLEN64_WARM_PRIMER steps=(\d+)", raw)[1]) if warm else 0
    # Decode only the guest case key, frozen expectation and observation for scoring.
    words = [(r[1:3], r[7], r[6]) if warm else (r[1:3], r[4], r[5]) for r in rows]
    return primer, steps, words, re.sub(rb"steps=\d+", b"steps", raw)


def family(group):
    require(group in DP | AI | IP2, "unclassified failure")
    return "DP" if group in DP else "AI" if group in AI else "IP2"


def check_error(group, key, delta):
    if group in DP:
        require(1 <= key[1] <= (10 if group == "next_progress" else 4), "unexpected DP field")
    elif group in AI:
        require(key[1] in ((3, 4) if group == "next_paused" else (1, 2))
                and not delta & ~0x40000fc0, "unexpected AI field")
    else:
        require(group in IP2 and delta == 0x400, "unexpected IP2 discrepancy")


def compare(group, a, b):
    primer, steps, rows, rest = a
    other_primer, other_steps, other, other_rest = b
    fixed = introduced = different = 0
    errors = []
    for side in (rows, other):
        missed = []
        for key, expected, observed in side:
            if expected != observed:
                check_error(group, key, expected ^ observed)
                missed.append(f"{key[0]}.{key[1]}")
        errors.append(missed)
    for (k, expected, x), (k2, expected2, y) in zip(rows, other):
        require((k, expected) == (k2, expected2), "unmatched records")
        if x != y:
            if group in DP:
                require(k[1] == 3 and group != "next_flush" and abs(x-y) == 8, "unexpected DP delta")
            else:
                require(group not in AI and x ^ y == 0x400, "unexpected change")
            fixed += y == expected
            introduced += x == expected
            different += expected not in (x, y)
    require((rest != other_rest) == bool(fixed + introduced + different), "unexplained log difference")
    return [other_primer-primer, other_steps-steps, len(rows), len(other), *map(len, errors),
            fixed, introduced, different, *(e[0] if e else None for e in errors)]


def reduce_logs(paths, jobs):
    inventories = [inventory(p, jobs, VERSIONS[v][0]) for p, v in zip(paths, VERSIONS, strict=True)]
    require(inventories[0][1] == inventories[1][1], "inputs differ")
    data = {}
    normal = {}
    drift = {version: {} for version in VERSIONS}
    for key, job in sorted(jobs.items()):
        sessions = [session(p, job, v, counts[key], tokens[key])
                    for p, v, (counts, tokens) in zip(paths, VERSIONS, inventories, strict=True)]
        for version, entry in zip(VERSIONS, sessions, strict=True):
            if "-silent-" in key:
                peer = key.replace("-silent-", "-")
                matched = normal.pop((version, peer))
                changes = [f"{a[0][0]}.{a[0][1]}" for a, b in zip(matched, entry[2], strict=True) if a != b]
                if changes:
                    drift[version][peer] = changes
            else:
                normal[version, key] = entry[2]
        row = compare(profile(key), *sessions)
        if key.endswith("-pipeline"):
            data[key] = row
        else:
            require(not any(row[:2] + row[4:]) and row[2] == row[3], "default changed")
    require(not normal, "unpaired image")
    return dict(ledger_sha256=HASH, fields=list(FIELDS), pipeline=data, observer_drift=drift)


def validate(key, job, row):
    group = profile(key)
    warm = key.startswith("obs-")
    changed = job["framed_sha256"] != job["drain_sha256"]
    require(len(row) == len(FIELDS) and all(type(x) is int for x in row[:9]), "bad summary row")
    primer, steps, a, b, x, y, fixed, introduced, different, first, second = row
    require(abs(primer) < run.LIMIT and abs(steps) < run.LIMIT and (warm or not primer), "invalid steps")
    require(changed == bool(primer or steps or fixed or introduced or different), "wrong changed job")
    require(min(fixed, introduced, different) >= 0 and
            fixed + introduced + different <= min(a, b), "impossible transition counts")
    control, start, counts = run.GROUPS[group]
    keys = [f"{cid}.{i}" for cid, n in zip([control, *range(start, start+len(counts)-1)], counts)
            for i in range(n)]
    for n, errors, where, version in [(a, x, first, "framed"), (b, y, second, "drain")]:
        result = "ValueError" if warm else "run.FailedObservation"
        require(0 < n <= len(keys) and 0 <= errors <= n and
                job[version+"_result"] == (result if errors else "pass"), "wrong failure status")
        if not errors:
            require(where is None and n == len(keys), "incomplete pass")
        elif warm:
            require(n == len(keys) and where in keys and keys.index(where)+errors <= n, "bad discovery failure")
        else:
            require(errors == 1 and where == keys[n-1], "bad fail-fast prefix")
    if warm:
        require(x-fixed == y-introduced >= different and x+introduced <= a, "wrong discovery accounting")
    else:
        require((fixed, introduced, different) == (int(a < b), int(b < a), 0), "wrong prefix accounting")
    return "warm" if warm else "cold"


def summary(data, jobs):
    require(set(data) == {"ledger_sha256", "fields", "pipeline", "observer_drift"} and
            data["ledger_sha256"] == HASH and data["fields"] == list(FIELDS), "wrong summary format")
    require(data["observer_drift"].keys() == VERSIONS.keys(), "missing observer panel")
    for drift in data["observer_drift"].values():
        for key, slots in drift.items():
            require(key in jobs and "-silent-" not in key and len(slots) == len(set(slots)) > 0
                    and all(re.fullmatch(r"[0-9]{4}\.[0-9]{1,3}", k) for k in slots), "bad observer entry")
    require(set(data["pipeline"]) == {k for k in jobs if k.endswith("-pipeline")}, "incomplete pipeline")
    totals = defaultdict(Counter)
    for key, job in jobs.items():
        require(job["original_sha256"] == job["framed_sha256"], "annotation changed log")
        if key.endswith("-default"):
            require(job["framed_result"] == job["drain_result"] == "pass" and
                    job["framed_sha256"] == job["drain_sha256"], "default mismatch")
            continue
        row = data["pipeline"][key]
        mode = validate(key, job, row)
        t = totals[mode]
        t["jobs"] += 1
        t["failed"] += bool(row[4])
        t["planned"] += sum(run.GROUPS[profile(key)][2])
        t["primer_changed"] += bool(row[0])
        t["steps_changed"] += bool(row[1])
        words = sum(row[6:9])
        t["word_jobs"] += bool(words)
        t["step_only"] += bool((row[0] or row[1]) and not words)
        t["changed_words"] += words
        for name, n in zip(FIELDS[2:9], row[2:9], strict=True):
            t[name] += n
            if row[4]:
                totals[mode+"_"+family(profile(key))][name] += n
    return totals


def encoded(data):
    # One fixed-width vector per job. No raw payloads, runner output or private metadata.
    doc = {key: value for key, value in data.items() if key != "pipeline"}
    lines = [json.dumps(doc, indent=2)[:-2] + ',\n  "pipeline": {']
    lines.append(",\n".join(f'    "{k}": {json.dumps(v)}' for k, v in sorted(data["pipeline"].items())))
    return "\n".join(lines) + "\n  }\n}\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matrices", nargs=2, type=Path, metavar=("OVERLAP", "WAIT"))
    args = parser.parse_args()
    jobs = ledger()
    if args.matrices:
        data = reduce_logs(args.matrices, jobs)
        summary(data, jobs)
        print(encoded(data), end="")
    else:
        print(json.dumps(summary(json.loads(REVIEW.read_bytes()), jobs), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
