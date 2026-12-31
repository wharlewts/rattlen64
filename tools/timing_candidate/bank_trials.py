"""Replay frozen Wave 5 prediction bands against the two archived visits."""
import argparse
import csv
from hashlib import sha256
from functools import cache
import io
import re
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
TABLES = HERE.parents[1] / "docs/validation"
VISITS = (2011, 2015)
REPEATS = (1, 2, 3)
PIN = {
    "pair": "54526d80d421c7dae92e56fb1bb8c119febd0cf64c11b9e5e09df0afaf568ddc",
    "vi": "5ba78afd43a328e2747ac32eaf22568f7f4a372419b4638174c96f6356211ce7",
    "pair_inventory": "e27f80e81f9360511fbaa764481c4cb498f9bc685d3f1c906d4af0ffe69b0f7a",
    "vi_inventory": "58434c1a8db603ba41dba3b479decc93dd6be9de851bb21846987b2ab6fa0490",
    "bands": "5b1f5b578d1555d1817aaf6c445930fa9a996cf58c4af49cca6e1eece40f8011",
    "model": "d6b399838129cc5b42bd3213e60bd511a1e5fc0f5406bfbb426ff63e404f29ed",
    "plan": "da900ba2034f5482a980d62a20a216a32b47ffab1f71501cbc95c8e8f9d54fa9",
}


def inputs():
    paths = dict(bands=TABLES / "wave5-vi-bank-conflict.json",
                 plan=HERE / "bank-plan.md", model=HERE / "vi_bank_conflict_score.py")
    for key in ("pair", "vi"):
        paths[key] = TABLES / f"critical-{key}-observations.csv"
        paths[key + "_inventory"] = TABLES / f"critical-{key}.csv"
    return {k: path.read_bytes() if path.is_file() else b"" for k, path in paths.items()}


def observations(files, key):
    def rows(name):
        return csv.DictReader(io.StringIO(files[name].decode()), strict=True)

    roms = {r["layout"]: r["rom_sha256"] for r in rows(key + "_inventory")}
    sums = {}
    for row in rows(key):
        name = row["layout"]
        if row["rom_sha256"] != roms.get(name):
            raise ValueError("unrecognized layout or ROM")
        for visit in VISITS:
            trial = (name, visit, row["repeat"])
            if trial in sums:
                raise ValueError("duplicate trial")
            word = row.get(f"sum_{visit}") or ""
            sums[trial] = int(word, 16) if re.fullmatch("[0-9a-f]{8}", word) else None
    return sums


def group(bands, sums, contrast=False):
    rows = []
    for layout, (lo, hi) in bands.items():
        for visit in VISITS:
            for repeat in REPEATS:
                trial = dict(layout=layout, visit=visit, repeat=repeat, band=[lo, hi],
                             observed=None, inside=None, gap=None)
                if contrast:
                    active, blank = (sums.get((f"cv-a0-{layout}-{mode}", visit, str(repeat)))
                                     for mode in ("active", "blank"))
                    trial.update(active=active, blank=blank)
                    value = None if None in (active, blank) else active - blank
                else:
                    value = sums.get((layout, visit, str(repeat)))
                if value is not None:
                    trial.update(observed=value, inside=lo <= value <= hi,
                                 gap=value - min(hi, max(lo, value)))
                rows.append(trial)
    return dict(expected=len(rows), covered=sum(r["inside"] is True for r in rows),
                missing=sum(r["inside"] is None for r in rows), rows=rows)


def attach_prediction(rows, values, count):
    """Record all exact model matches without estimating a silicon phase."""
    if len(values) != count or [min(values), max(values)] != rows[0]["band"]:
        raise ValueError("unexpected phase count or prediction envelope")
    for row in rows:
        row["matching_phases"] = [i for i, value in enumerate(values) if value == row["observed"]]


def add_phases(report, files):
    import vi_bank_conflict_score as model

    @cache
    def stalls(prime, request, active):
        return model.project(prime, request, active=active)

    def prediction(row, active):
        return stalls(int(row["prime_pa"], 16), int(row["request_pa"], 16), active)

    count = len(range(0, 3 * model.LINE_TICKS, model.PCLOCK))
    phases = dict(count=count, first_tick=0, tick_stride=model.PCLOCK,
                  active_minus_blank={}, paired={"active": {}, "blank": {}})
    for row in csv.DictReader(io.StringIO(files["pair_inventory"].decode())):
        name = row["layout"]
        base = (10 if row["kind"] == "p" else 9) * model.ITERATIONS
        for mode, layouts in phases["paired"].items():
            layouts[name] = (base + prediction(row, mode == "active")).tolist()
            group_rows = report["paired"][mode][row["state"]]["rows"]
            trials = [r for r in group_rows if r["layout"] == name]
            attach_prediction(trials, layouts[name], count)
    for row in csv.DictReader(io.StringIO(files["vi_inventory"].decode())):
        if row["mode"] == "active":
            state = row["state"]
            delta = (prediction(row, True) - prediction(row, False)).tolist()
            phases["active_minus_blank"][state] = delta
            attach_prediction(report["active_minus_blank"][state]["rows"], delta, count)
    report["phases"] = phases


def score(files=None, phases=False):
    files = inputs() if files is None else files
    hashes = {key: sha256(data).hexdigest() for key, data in files.items()}
    errors = [k for k in PIN if hashes.get(k) != PIN[k]]
    report = dict(status="invalid", release="open", observed_initial_tick=None, mode="pipeline projection",
                  oracle="archived warm sums", diagnostic_visit=2011, replication_visit=2015,
                  source=sha256(Path(__file__).read_bytes()).hexdigest(),
                  inputs=hashes, errors=errors, historical_conflicts=16,
                  identifiable_conflicts=12, unidentified_conflicts=4,
                  denominators=dict(hot=36, miss=36, vi_hot=6, x13=6, x20=6))
    if any(k not in ("pair", "vi") for k in errors):
        return report
    model = json.loads(files["bands"])
    samples = {}
    for key in ("pair", "vi"):
        try:
            samples[key] = observations(files, key)
        except (ValueError, KeyError, TypeError, csv.Error):
            samples[key] = {}  # Quarantine malformed archive, retain all expected slots.
    paired = {}
    for mode, prediction in model["paired_conflicts"].items():
        paired[mode] = {state: group({k: v for k, v in prediction["bands"].items()
                                     if k.endswith("-" + state)}, samples["pair"])
                        for state in ("hot", "miss")}
    vi = {k: group({k: v["model"]}, samples["vi"], contrast=True)
          for k, v in model["active_minus_blank"].items()}
    vi["x13"]["positive_prediction"] = model["active_minus_blank"]["x13"]["model"][0] > 0
    report.update(paired=paired, active_minus_blank=vi)
    if not errors:
        if phases:
            add_phases(report, files)
        groups = list(vi.values()) + [g for mode in paired.values() for g in mode.values()]
        complete = all(g["covered"] == g["expected"] for g in groups)
        report["status"] = "pending" if complete and vi["x13"]["positive_prediction"] else "rejected"
    return report


def encode(report):
    return (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()


def verify(raw, report):
    return report["status"] != "invalid" and raw == encode(report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path, help="compare a saved report byte for byte")
    parser.add_argument("--phases", action="store_true",
                        help="include phase vectors and exact matches at each simulated tick")
    args = parser.parse_args()
    try:
        report = score(phases=args.phases)
        if args.verify:
            if not verify(args.verify.read_bytes(), report):
                print("invalid bank receipt", file=sys.stderr)
                return 2
        else:
            sys.stdout.buffer.write(encode(report))
        return 2 if report["status"] == "invalid" else 1
    except (OSError, ValueError) as error:
        print(f"invalid bank evidence, release open: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
