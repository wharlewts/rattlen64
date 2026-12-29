"""Replay the two frozen service hypotheses on packaged observers, offline only."""
import re
import secrets

from audit_pair import digest, require
import drain_ip2 as probe
from drain_qualification_images import IMAGES, NAMES, load, manifest

REFERENCE = probe.HERE.parents[1] / "tools/timing_candidate/drain-probe.json"
HISTORICAL = "9c93881e806c15a22900cf5964c220c61979fed410a31c9a3cb2238b01735e39"
OBSERVERS = ("normal", "silent")
PRIMARY = [*range(15), *range(18, 24), 26]
FROZEN_SHA256 = "25024f30baaf9d96d060c8f085bb8bed74602160985eafd91464621d7e8deec3"


def reference():
    report = probe.read_report(REFERENCE)
    status = probe.check(report)
    require(status["inputs_sha256"] == HISTORICAL and status["invalid_contrasts"] == 0
            and all(status["disjoint_ranges"][o]["interaction"] == PRIMARY for o in OBSERVERS),
            "historical synthetic baseline changed")
    return report["runs"]


def plan(kind, i, nonce):
    return dict(schema=1, profile=NAMES[i%2], domain="I_boot", reset="warm", loader="libdragon",
                controllers="none", memory_bytes=8 << 20, kind=kind, phase=probe.PHASES[i//2],
                silent=bool(i%2), limit=probe.run.LIMIT, pipeline=True,
                runner_sha256=probe.runner_ids()[kind][i//2], rom_sha256=IMAGES[NAMES[i%2]],
                bundle_sha256=digest(probe.canonical(manifest())), nonce=nonce)


def predict(bundle, out, executables):
    images = load(bundle)
    reference()
    runners = dict(overlap=executables[:3], wait_first=executables[3:])
    require({k: [digest(p.read_bytes()) for p in paths] for k, paths in runners.items()}
            == probe.runner_ids(), "wrong runner or phase order")
    require(not out.resolve().is_relative_to(probe.HERE.parents[1]), "private output only")
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    seen = {0}
    with probe.registered():
        for i in range(6):
            for kind in probe.KINDS:
                nonce = secrets.randbits(64)
                while nonce in seen:
                    nonce = secrets.randbits(64)
                seen.add(nonce)
                pre = plan(kind, i, f"{nonce:016x}")
                base = out / f"{kind}-{i}"
                base.with_suffix(".pre.json").write_bytes(probe.canonical(pre))
                row = probe.trial(runners[kind][i//2], images[i%2], pre["silent"], nonce, pre["phase"])
                require(row["invalid_trials"] == 0, "model control gate failed")
                base.with_suffix(".result.json").write_bytes(probe.canonical(probe.compact(row)))
    return verify(out)[0]


def read_one(base, kind, i, used, logs):
    pre = probe.read_report(base.with_suffix(".pre.json"))
    nonce = pre["nonce"]
    require(re.fullmatch("[0-9a-f]{16}", nonce) and int(nonce, 16) and nonce not in used,
            "invalid or repeated model nonce")
    used.add(nonce)
    require(probe.canonical(pre) == probe.canonical(plan(kind, i, nonce)), "wrong model inputs")
    row = probe.read_report(base.with_suffix(".result.json"))
    require(set(row) == set(probe.compact(row)) and all(probe.canonical(row[k]) ==
            probe.canonical(pre[k]) for k in ("phase", "silent", "rom_sha256", "runner_sha256"))
            and row["nonce_sha256"] == digest(bytes.fromhex(nonce)), "wrong model run identity")
    log = row["log_sha256"]
    require(re.fullmatch("[a-f0-9]{64}", log) and log not in logs, "bad or repeated model log")
    logs.add(log)
    require(all(type(row[k]) is int and 0 < row[k] <= probe.run.LIMIT for k in ("steps", "primer_steps")),
            "wrong model horizon")
    return row


def decode(aux):
    require(type(aux) is list and len(aux) == len(probe.KEYS)
            and all(type(v) is int and 0 <= v < 2**32 for v in aux), "bad auxiliary array")
    result = probe.score(dict(zip(probe.KEYS, aux, strict=True)))
    require(not result["invalid_trials"], "failed control, overflow or invalid final state")
    return result


def summarize(rows):
    old = reference()
    raw = {k: [row["aux"] for row in rows[k]] for k in probe.KINDS}
    results = {k: [decode(values) for values in raw[k]] for k in probe.KINDS}
    disjoint = {o: probe.separated(results, i) for i, o in enumerate(OBSERVERS)}
    drift = {k: [probe.differences(runs[i], runs[i+1]) for i in (0, 2, 4)]
             for k, runs in results.items()}
    historical = {k: [probe.differences(decode(prev["aux"]), now)
                      for prev, now in zip(old[k], results[k], strict=True)] for k in probe.KINDS}
    summary = dict(receipt_sha256=digest(probe.canonical(rows)),
                   aux_sha256=digest(probe.canonical(raw)), disjoint=disjoint,
                   historical_differences=historical, observer_drift=drift,
                   unresolved_controls=0, rom_sha256=IMAGES, historical_sha256=HISTORICAL)
    return summary, results


# Freeze two independent 12-leg batches before held-out replay. Only extrema,
# not raw results, are encoded here as differences from the synthetic panel.
BATCHES = (
    "d68a945cfdf2b84f77482391017bfa02f20b8b8782bf6ea65b8d08fc9195bfc0",
    "3be3376f80934f2a1ec5281965b8d1a45f5062f812739320d0726e08058dccc6",
)
HOLDOUT = "ffcd301a5574a211d2807e8f85d95b7af2bef4f3977452d07957b3bdb6f1c822"
RECEIPTS = (
    "6b8fd35af6ee1ebdd291b3844881b8ccbf564789b7a7f7adba489649cefcbbbb",
    "f0d869947d987eda017f09a56b935b971fd0729c3674c13ba2b234201e4ea5e0",
    "c37501ee65d52b2251456e3c2f1a789fae016ffb47cda25dfb91c0ee3b7b6896",
)
FIELDS = ("count", "read", "ip2", "mask", "pending", "late_ip2", "interaction")


def vector(row, field):
    key = "contrasts" if field == "interaction" else "trials"
    return [sample[field] for sample in row[key]]


def bounds(rows):
    return {f: [[min(col), max(col)] for col in zip(*(vector(row, f) for row in rows), strict=True)]
            for f in FIELDS}


def baseline():
    old = reference()
    return {o: {k: bounds([decode(r["aux"]) for r in old[k][i::2]]) for k in probe.KINDS}
            for i, o in enumerate(OBSERVERS)}


def frozen():
    result = baseline()
    for group in result["normal"].values():
        for i in range(1, 96, 4):
            lo, hi = group["read"][i]
            require(lo == hi and lo & 8, "MI.VI reference changed")
            group["read"][i] = [lo-8, hi-8]
    overlap, wait = (result["silent"][k] for k in probe.KINDS)
    for index in (26, 30):
        overlap["count"][index] = [13, 14]
    overlap["interaction"][1] = [2, 3]
    overlap["interaction"][4] = [0, 1]
    for index in (31, 35, 43):
        wait["count"][index] = [23, 24]
    for index in (33, 34):
        wait["count"][index] = [20, 20]
    for i, pair in ((5, [7, 7]), (6, [4, 5]), (7, [4, 5]), (8, [4, 5]), (14, [1, 1])):
        wait["interaction"][i] = pair
    require(digest(probe.canonical(result)) == FROZEN_SHA256, "changed frozen bounds")
    return result


def compare(row, limits):
    """Preserve all distances outside inclusive ranges, without any phase choice."""
    misses = {}
    for field in FIELDS:
        values = zip(vector(row, field), limits[field], strict=True)
        misses[field] = [[i, v, lo, hi] for i, (v, (lo, hi)) in enumerate(values) if not lo <= v <= hi]
    primary = [i for i, *_ in misses["interaction"] if i in PRIMARY]
    raw = {i for f in FIELDS[:-1] for i, *_ in misses[f]}
    return dict(misses=misses, unresolved_primary=primary, unresolved_trials=len(raw),
                unresolved_contrasts=len(misses["interaction"]))


def verify(folder, used=None, logs=None):
    used = set() if used is None else used
    logs = set() if logs is None else logs
    rows = {k: [read_one(folder / f"{k}-{i}", k, i, used, logs) for i in range(6)] for k in probe.KINDS}
    summary, results = summarize(rows)
    fixed = frozen()
    summary["frozen_sha256"] = digest(probe.canonical(fixed))
    for label, limits in (("comparisons", fixed), ("historical_comparisons", baseline())):
        summary[label] = {k: [compare(r, limits[OBSERVERS[i%2]][k])
                              for i, r in enumerate(results[k])] for k in probe.KINDS}
    return summary, results


def totals(comparisons):
    rows = [row for group in comparisons.values() for row in group]
    return dict(trials=sum(r["unresolved_trials"] for r in rows),
                contrasts=sum(r["unresolved_contrasts"] for r in rows),
                primary=sum(len(r["unresolved_primary"]) for r in rows))


def check_freeze(first, second, held):
    used, logs = set(), set()
    data = [verify(d, used, logs) for d in (first, second)]
    require(tuple(s["aux_sha256"] for s, _ in data) == BATCHES, "changed calibration batch")
    rebuilt = {o: {k: bounds([row for _, runs in data for row in runs[k][i::2]])
                   for k in probe.KINDS} for i, o in enumerate(OBSERVERS)}
    require(rebuilt == frozen(), "changed calibration intervals")
    last, _ = verify(held, used, logs)
    require(last["aux_sha256"] == HOLDOUT, "changed held-out batch")
    reports = []
    for i, item in enumerate((data[0][0], data[1][0], last)):
        require(item["receipt_sha256"] == RECEIPTS[i], "changed archived result records")
        drift = sum(len(d["count"]) for rows in item["observer_drift"].values() for d in rows)
        reports.append(dict(aux_sha256=item["aux_sha256"], observer_count_differences=drift,
                            historical=totals(item["historical_comparisons"]),
                            packaged=totals(item["comparisons"])))
    return dict(batches=reports, frozen_sha256=digest(probe.canonical(rebuilt)))
