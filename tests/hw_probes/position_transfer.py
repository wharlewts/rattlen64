"""Reconstruct transfer of the fixed position thresholds to packaged images."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import position_replication as replication
from slot_replay import POS, TOOL, geo, position, read, require, vipos
from vipos_qualification_images import PINS, canonical, pair

ARCHIVE = TOOL / "position-transfer.json"
ARCHIVE_SHA = "4ed01a2f745d6adc40f0b20f61ee6fdd5f0f5b14fc2f0025bac03fa420a02ae6"
REPEAT = TOOL / "position-transfer-repeat.json"
REPEAT_SHA = "e3a61e313ebdc6dca39e0fd9c552e6a32629e894c10dff37b3a852d581f3e879"
PLAN = TOOL.parents[1] / "docs/validation/position-transfer.md"
PLAN_SHA = "5fd879108d726ebfbdaccf71e5d4e45ad54d7abcc08dd4fce2871dc7f89fe01d"


def load_archive(path):
    for source, digest in ((ARCHIVE, ARCHIVE_SHA), (REPEAT, REPEAT_SHA)):
        if path.resolve() == source.resolve():
            require(sha256(path.read_bytes()).hexdigest() == digest, "changed packaged archive")
    return read(path)


def scope():
    frozen = PLAN.read_bytes().split(b"\n## Packaged replay results", 1)[0]
    require(sha256(frozen).hexdigest() == PLAN_SHA, "changed transfer plan")
    training = replication.baseline()
    images = {span: [PINS[name][2] for name in pair(study)] for span, study in vipos.STUDIES.items()}
    for hashes in images.values():
        for value in hashes:
            require(frozen.count(value.encode()) == 1, "image outside frozen plan")
    return dict(frozen=replication.FROZEN, plan_sha256=PLAN_SHA,
                runner_sha256={k: training["runner_sha256"][k] for k in POS},
                position_images=images, scope=geo.SCOPE, max_steps=geo.LIMIT,
                half_line="service", primer="same-image", band=geo.BAND)


def build(folder):
    meta = scope()
    names = [f"{key}-{span}.json" for key in POS for span in vipos.STUDIES]
    require({p.name for p in folder.glob("*.json")} == set(names), "unexpected transfer panel inventory")
    inputs = [read(folder / name) for name in names]
    for row, study in zip(inputs, list(vipos.STUDIES.values()) * len(POS), strict=True):
        require(row["band"] == geo.BAND and row["unresolved_hardware_cells"] == 4
                and row["outcome"] == vipos.summarize(study, row["profiles"]), "stale summary")
    data = geo.reduce_inputs(inputs, meta["position_images"], meta["runner_sha256"],
                             vipos.STUDIES, vipos.contrast)
    return dict(**meta, positions=data, positions_sha256=sha256(canonical(data)).hexdigest())


def identity(cell):
    return cell["name"], cell["span"], cell["observer"], cell["bank"]


def score(report, details=False):
    meta = scope()
    require(set(report) == set(meta) | {"positions", "positions_sha256"}
            and canonical({k: report[k] for k in meta}) == canonical(meta), "changed transfer identity")
    data = report["positions"]
    require(set(data) == {"vectors", "series"}, "wrong transfer schema")
    require(data != replication.baseline()["position"] and data != read(replication.REPEAT)["positions"],
            "reused synthetic panel")
    result = replication.score(report)
    require(sha256(canonical(data)).hexdigest() == report["positions_sha256"], "changed transfer inputs")
    previous = {identity(c): c["bounds"] for c in position(replication.baseline()["position"])}
    panels, cells = {}, []
    for cell in position(data):
        name, span, observer, bank = identity(cell)
        ok = replication.classify(name[0], span, *cell["bounds"])
        key = f"{observer}-{bank}"
        panel = panels.setdefault(name[0] + span, {}).setdefault(key, Counter())
        panel[{True: "matched", False: "missed", None: "unscored"}[ok]] += 1
        prior = previous[identity(cell)]
        panel["changed"] += int(cell["bounds"] != prior)
        if details:
            cells.append(dict(**cell, training_bounds=prior, transfer=ok))
    result.update(panels=panels, model_legs=len(POS)*len(vipos.STUDIES)*12, failed_controls=0)
    if details:
        result["cells"] = cells
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    actions = cli.add_mutually_exclusive_group()
    actions.add_argument("--build", type=Path, help="private packaged reports")
    actions.add_argument("--archive", type=Path, default=ARCHIVE, help="reduced transfer batch")
    cli.add_argument("--cells", action="store_true", help="include all signed interactions")
    args = cli.parse_args()
    if args.build and args.cells:
        cli.error("use --cells on a reduced archive")
    report = build(args.build) if args.build else load_archive(args.archive)
    result = score(report, args.cells)
    print(json.dumps(report if args.build else result, separators=(",", ":")))
