"""Check the frozen NTSC experiment. Exit 1 means a valid, rejected candidate."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys

from ntsc_capture import HERE, REVISION, ROOT, RUNNERS, TREES, WARM_TREES, check_sources, digest
from ntsc_short import RUNNERS as WARM_RUNNERS

FIELD = ROOT / "docs/validation/vi-field-timing.json"
COP1 = ROOT / "docs/validation/cop1-vi-console.json"
TARGETS = ROOT / "tools/external_suites/timing_roms_counts.csv"
REPLAY = HERE / "ntsc-replay.json"
PINS = {
    FIELD: "0d96e85679a8e9ee86c9a1cc4c988f1ce090a72300bdfbbf69ed66ac0ed5aabb",
    COP1: "2d904a0f5c46fcc9ace5e152bdb420515de4524fa1831cb94b86801eb06e270c",
    TARGETS: "304898b405b21d97408df9939e3b76f697496122ee4bb8bdda44362144978498",
    TARGETS.with_name("run_external_suites.py"): "57a64c48d4c834ba31a305f9022866e729e6c5b27050bbdd4d7c5e1339974ec6",
    TARGETS.with_name("generate_manifest.py"): "32b428497608dfd7fc9015641ae2417c5d96a01e894e9739853a771311915c8f",
    REPLAY: "ded4d440e860e0c8b7e58146ac3e54483f2c481d9586456bc70ace6060693361",
    HERE / "ntsc-plan.md": "ce7e55e382af8c2f3864d086ecded5229340a41a625183a4a424bd1712923d63",
    HERE / "ntsc-cadence.patch": "3e4cff39a71c583bcff6f145a50334b2248f3fba30137dfadcb7cc73d8bd3457",
    HERE / "ntsc-contention.patch": "9661e881b8c9b591dacc8734d6f3dd174cf19d0c28917e8e3bce529528cefb7a",
    HERE / "ntsc_capture.py": "e6d4a6ba0a9bac755c1de1da222ff319bc6a2e75a27cdc860c37e3232c5b1181",
    HERE / "ntsc_short.py": "c226a66064a02f76dfbcc4415243052f5e86a4f1a731fa81b1e489e51161e564",
    HERE / "ntsc-warm.patch": "5c3417d4bb4121c4a23a921b60f29cfb1e0eaebf6a5d8c5b58140d87b2d95b3e",
    HERE / "ntsc-short-baseline.json": "ab17c5dc6cc91c4ed5f409eee559f659870913aae8c670f5663fdd0373e58f54",
    HERE / "ntsc-short-cadence.json": "7bd989b8b3444e2709113be6edb4264144bb440359df02deca15b2a8b937668f",
    HERE / "ntsc-short-contention.json": "5b0ed213a40200cad5100947a6bfd8ec6869f865f023e2b6b70aadc51e25fb1e",
}
COUNT_BANDS = {"scanout": [762658, 762678], "empty_v_video": [762657, 762672],
               "h_sync_3101": [764629, 764646]}


def project(arm, contention):
    """Field projection in exact integer phase units, independent of the observations."""
    pclock = 24_340_906
    half = (3102 if arm == "h_sync_3101" else 3094) * 23_437_500
    cycles = iterations = 0
    while cycles * pclock < 512 * half:
        cycles += 6
        cycles += cycles % 3 == 1
        line, phase = divmod(cycles * pclock, half)
        if contention and arm != "empty_v_video" and 37 <= line < 511:
            phase += ((line - 37) % 2) * half
            age = (phase * 40 % (2 * half)) // 40
            wait = max(0, 11 * 36_511_359 - age)
            cycles += (wait + pclock - 1) // pclock
            cycles += cycles % 3 == 1
        cycles += 21
        iterations += 1
    return dict(iterations=iterations, count=(512 * half + pclock) // (2 * pclock))


def residuals(prediction, values, band):
    errors = [prediction - value for value in values]
    return dict(prediction=prediction, interval=band, inside=band[0] <= prediction <= band[1],
                observed=values, residuals=errors, exact=errors.count(0),
                mae=sum(map(abs, errors)) / len(errors))


def geometry(pairs, contention):
    predictions = {arm: project(arm, contention) for arm in COUNT_BANDS}
    result = {}
    for profile, pair in pairs.items():
        captures = pair["console_captures"]
        samples = [dict(record=c["record_sha256"], observer=c["observer"], rep=i)
                   for c in captures for i in range(2)]
        rows = {}
        for arm, ops in pair["console_ranges"].items():
            predicted = predictions[arm]
            lo, hi = COUNT_BANDS[arm]
            rows[arm] = dict(holdout=arm == "h_sync_3101", count_window=[lo, hi],
                             count_inside=lo <= predicted["count"] <= hi, operations={})
            for op, limits in ops.items():
                measures = [v[op] for c in captures for v in c["measurements"][arm]]
                rows[arm]["operations"][op] = {
                    key: residuals(predicted[key], [m[key] for m in measures], band)
                    for key, band in limits.items()}
        contrasts = {}
        if "empty_v_video" in rows:
            for op, active in rows["scanout"]["operations"].items():
                empty = rows["empty_v_video"]["operations"][op]
                contrasts[op] = {}
                for key, a in active.items():
                    b = empty[key]
                    observed = [x - y for x, y in zip(a["observed"], b["observed"], strict=True)]
                    contrasts[op][key] = residuals(a["prediction"] - b["prediction"], observed,
                                                  [min(observed), max(observed)])
        result[profile] = dict(samples=samples, arms=rows, active_minus_empty=contrasts)
    return result


def controls(archive):
    rows = {}
    for profile in ("generic", "fixture_shaped_extension"):
        data = archive[profile]
        observations = data["console"]["measurements"]
        for identity, sample in zip(data["capture_identities"], observations, strict=True):
            name = identity["capture"]
            model = data["model"]["pipeline"][name.rsplit("-", 1)[0]]
            for op, values in sample.items():
                for arm in ("control_count", "vi_count"):
                    ref = values[arm]
                    pred = model[op][arm]
                    values_seen = [r[op][arm] for c, r in zip(data["capture_identities"], observations)
                                   if c["rom_sha256"] == identity["rom_sha256"]]
                    lo, hi = min(values_seen), max(values_seen)
                    rows[f"{name}/{op}/{arm}"] = dict(observed=ref, prediction=pred, error=pred-ref,
                                                      interval=[lo, hi], inside=lo <= pred <= hi)
    return rows


def score_controls(history, predictions, parent=None):
    if predictions.keys() != history.keys() or (parent is not None and parent.keys() != history.keys()):
        raise ValueError("short loop control IDs differ")
    results = {}
    for name, row in history.items():
        value = predictions[name]
        if type(value) is not int or not 0 < value < 65536:
            raise ValueError("invalid short loop count")
        error = value - row["observed"]
        lo, hi = row["interval"]
        lost = bool(error and not row["error"])
        lost_parent = bool(error and parent is not None and parent[name] == row["observed"])
        results[name] = dict(observed=row["observed"], prediction=value, error=error, interval=[lo, hi],
                             inside=lo <= value <= hi, lost_exact=lost, lost_parent=lost_parent)
    return results


def warm_run(model):
    run = json.loads((HERE / f"ntsc-short-{model}.json").read_bytes())
    if run["model"] != model or run["runner_sha256"] != WARM_RUNNERS[model]:
        raise ValueError("short loop runner identity mismatch")
    if set(run["logs"]) != {name.split("/")[0] for name in run["controls"]}:
        raise ValueError("missing or unexpected warm log")
    return run["controls"]


def fixtures(run, targets):
    suites = {}
    for suite, rows in targets.items():
        counts = run["cases"][suite]["iterations"]
        if counts.keys() != rows.keys():
            raise ValueError(f"{suite} operation IDs differ")
        ops = {op: dict(target=t, prediction=counts[op], error=counts[op]-t) for op, t in rows.items()}
        errors = [r["error"] for r in ops.values()]
        suites[suite] = dict(operations=ops, exact=errors.count(0), total=len(rows),
                             mae=sum(map(abs, errors)) / len(rows))
    return suites


def rejection(suites, fields, short):
    misses = [f"{suite}/{op}" for suite, data in suites.items()
              for op, row in data["operations"].items() if row["error"]]
    for profile, field in fields.items():
        for arm, data in field["arms"].items():
            if not data["count_inside"]:
                misses.append(f"{profile}/{arm}/Count")
            for op, results in data["operations"].items():
                for unit, score in results.items():
                    if not score["inside"]:
                        misses.append(f"{profile}/{arm}/{op}/{unit}")
        for op, results in field["active_minus_empty"].items():
            for unit, score in results.items():
                if not score["inside"]:
                    misses.append(f"{profile}/active_minus_empty/{op}/{unit}")
    for name, row in short.items():
        if (not row["inside"] or row["lost_exact"] or row["lost_parent"]
                or (name.endswith("/control_count") and row["error"])):
            misses.append("control/" + name)
    return misses


def report(source_root):
    for path, expected in PINS.items():
        if digest(path) != expected:
            raise ValueError(f"{path.name} digest mismatch")
    check_sources(source_root)
    targets = {"CP1": {}, "CPU": {}}
    with TARGETS.open() as src:
        for row in csv.DictReader(src):
            targets[row["rom"]][row["op"]] = int(row["target"])
    short = controls(json.loads(COP1.read_bytes()))
    runs = json.loads(REPLAY.read_bytes())
    fields = json.loads(FIELD.read_bytes())["pairs"]
    exact = sum(row["error"] == 0 for row in short.values())
    no_vi = sum(not row["error"] for k, row in short.items() if k.endswith("/control_count"))
    if len(short) != 228 or exact != 191 or no_vi != 114:
        raise ValueError("historical control inventory changed")
    scores = {}
    parent = warm_run("baseline")
    for model, expected in TREES.items():
        run = runs[model]
        if run["source_sha256"] != expected:
            raise ValueError(f"{model} replay source mismatch")
        if run["runner_sha256"] != RUNNERS[model]:
            raise ValueError(f"{model} replay runner mismatch")
        suites = fixtures(run, targets)
        score = dict(source_sha256=expected, runner_sha256=run["runner_sha256"], fixtures=suites)
        rows = score_controls(short, warm_run(model), parent)
        score["warm"] = dict(source_sha256=WARM_TREES[model], runner_sha256=WARM_RUNNERS[model],
                             exact=sum(not r["error"] for r in rows.values()),
                             inside=sum(r["inside"] for r in rows.values()),
                             no_vi_exact=sum(not r["error"] for k,r in rows.items() if k.endswith("/control_count")),
                             lost_exact=sum(r["lost_exact"] for r in rows.values()),
                             lost_parent=sum(r["lost_parent"] for r in rows.values()), rows=rows)
        if model != "baseline":
            projection = geometry(fields, model == "contention")
            failures = rejection(suites, projection, rows)
            score.update(projection=projection, misses=failures, rejected=bool(failures))
        scores[model] = score
    return dict(revision=REVISION, mode="pipeline", release="open", models=scores,
                pixel_type_cleared="skipped by console preflight",
                archived_controls=dict(exact=exact, no_vi_exact=no_vi, rows=short),
                inputs={str(p.relative_to(ROOT)): h for p, h in PINS.items()})


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source-root", type=Path, help="explicit historical checkout instead of Git archive")
    cli.add_argument("--verify", type=Path, help="compare an existing report to recomputed scores")
    args = cli.parse_args()
    try:
        scores = report(args.source_root)
        output = json.dumps(scores, indent=2, sort_keys=True) + "\n"
        if args.verify:
            if args.verify.read_bytes() != output.encode():
                raise ValueError("report differs from recomputed scores")
        else:
            sys.stdout.write(output)
        return int(scores["models"]["contention"]["rejected"])
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"invalid NTSC evidence, release open: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
