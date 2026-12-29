"""Check all MB fetch/refresh controls against the selected MB116 model panel."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path

from position_controls import ARCHIVE, CORNERS, KEYS, panel, sources
from slot_replay import ISO, evaluate, geo, metrics, read, require
from position_replication import baseline, classify
from vipos import SPAN240, contrast


def build(root):
    results = {}
    expected = [f"{k}-{c}" for k in KEYS for c in CORNERS]
    require(Counter((root/"ctrl-done").read_text().splitlines()) == Counter(expected), "wrong job set")
    for key in KEYS:
        results[key] = {}
        for corner in CORNERS:
            record = panel(root, root/"bins"/key, key, corner)
            require(record == read(root/"ctrlres"/f"{key}-{corner}.json"), "changed private result")
            results[key][corner] = record
    return dict(runners={k: baseline()["runner_sha256"][k] for k in KEYS}, data=results)


def inspect(record):
    table = record["series"]
    used, result = set(), {}
    require(set(table) == {"default", "pipeline"}, "missing timing mode")
    for mode, profiles in table.items():
        require(set(profiles) == {"normal", "silent"}, "incomplete reporting panel")
        for observer, refs in profiles.items():
            rows = geo.recover(SPAN240, mode, refs, record["vectors"], used)
            require(all(not r["failures"] for r in rows), "failed controls")
            if mode == "pipeline":
                for metric in contrast(SPAN240, rows):
                    limits = metric["interaction"]["bounds"]
                    result[observer+str(metric["cpu_bank"])] = dict(
                        bounds=limits, held=classify("M","240",*limits))
                result[observer+"2925"] = [row["visits"][4][3] for row in rows]
    require(used == set(record["vectors"]), "unreferenced vectors")
    return result


def historical():
    """Pair the 72 original schedules at fixed clock, phase, addressing and fetch."""
    scores, _ = evaluate(baseline())
    totals = {}
    for fetch in ("0", "1"):
        rows = Counter()
        for name in ISO:
            if name[2:4] != fetch+"1":
                continue
            enabled = metrics(scores[name])
            disabled = metrics(scores[name[:3]+"0"+name[4]])
            gap = disabled["distance"] - enabled["distance"]
            rows["closer" if gap < 0 else "farther" if gap > 0 else "tied"] += 1
            for label, result in (("on", enabled), ("off", disabled)):
                rows.update({label+"_"+key: value for key, value in result.items()})
        require(rows["closer"] + rows["farther"] + rows["tied"] == 18, "incomplete schedule pairs")
        totals[fetch] = dict(rows)
    return totals


def score(report):
    require(report["runners"] == {k: baseline()["runner_sha256"][k] for k in KEYS}
            and set(report["data"]) == set(KEYS), "wrong variants")
    base = {kind: dict(series=data["series"]["MB116"]["240"],
                       vectors=data["vectors"]) for kind, data in sources().items()}
    for row in base.values():
        keys = {k for mode in row["series"].values() for refs in mode.values() for k, _ in refs}
        row["vectors"] = {k: row["vectors"][k] for k in keys}
    result = {}
    for k, variant in dict(report["data"], MB116=base).items():
        require(set(variant) == set(CORNERS), "wrong four corners")
        tab = {c: inspect(variant[c]) for c in CORNERS}
        terms = [tab[c]["silent2925"] for c in CORNERS]
        signed = [d-c-b+a for a,b,c,d in zip(*terms, strict=True)]
        result[k] = dict(corners=tab, silent2925=signed, unresolved_hardware=16)
    return result


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--build", type=Path)
    args = cli.parse_args()
    record = build(args.build) if args.build else read(ARCHIVE)
    result = score(record)
    print(json.dumps(record if args.build else dict(selected=result, historical=historical()),
                     separators=(",", ":")))
