"""Reconstruct VI schedule comparisons without the builder or model binaries."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

import geometry_replay as geo
from audit_pair import require
import vipos
from phase_holdout import read

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools/timing_candidate"
sys.path.insert(0, str(TOOL))
from schedule import BASE, NAMES, PHASES

ISO = [k + str(p) for k, p in product(NAMES, PHASES)]
POS = [k for k in ISO if k[2:4] == "11"]


def build(folder):
    runners = {k: sha256((folder/"bins"/k).read_bytes()).hexdigest() for k in ISO}
    hardware_images = geo.references()[0]
    images = {s: [sha256((folder/"positions"/(study.group+suffix+".z64")).read_bytes()).hexdigest()
                  for suffix in ("", "-silent")] for s, study in vipos.STUDIES.items()}
    rows = [read(folder/"results"/f"{k}-{s}.json") for k in ISO for s in geo.STUDIES]
    iso = geo.reduce_inputs(rows, hardware_images, runners)
    reports = [read(folder/"posout"/f"{k}-{s}.json") for k in POS for s in vipos.STUDIES]
    for d, study in zip(reports, list(vipos.STUDIES.values())*len(POS), strict=True):
        require(d["outcome"] == vipos.summarize(study, d["profiles"]) and
                d["unresolved_hardware_cells"] == 4 and d["band"] == geo.BAND, "wrong position result")
    pos = geo.reduce_inputs(reports, images, {k: runners[k] for k in POS}, vipos.STUDIES, vipos.contrast)
    return dict(source=BASE, scope=geo.SCOPE, steps=geo.LIMIT, visits=geo.VISITS, band=geo.BAND,
                runner_sha256=runners, equal_images=hardware_images, position_images=images,
                equal=iso, position=pos)


def position(records):
    used, cells = set(), []
    require(set(records["series"]) == set(POS), "missing position runner")
    for name, groups in records["series"].items():
        require(set(groups) == set(vipos.STUDIES), "unknown geometry")
        for span, study in vipos.STUDIES.items():
            require(set(groups[span]) == set(geo.MODES), "wrong position modes")
            for mode, panels in groups[span].items():
                require(set(panels) == set(geo.OBSERVERS), "wrong position observers")
                for observer, refs in panels.items():
                    rows = geo.recover(study, mode, refs, records["vectors"], used)
                    require(all(not row["failures"] for row in rows), "position controls")
                    if mode == "pipeline":
                        for c in vipos.contrast(study, rows):
                            cells.append(dict(name=name, span=span, observer=observer,
                                              bank=c["cpu_bank"], **c["interaction"]))
    require(used == set(records["vectors"]), "unused position measurements")
    return cells


def metrics(scores):
    rows = [v for c in scores["cells"] for v in c["visits"].values()]
    require(all(None not in r["gaps"] for r in rows), "invalid comparison")
    require(all(not any(triplet) for s in scores["controls"].values()
                for p in s.values() for triplet in p.values()), "invalid replay controls")
    gaps = [abs(r["gaps"][2]) for r in rows]
    return dict(disagreement=sum(r["interaction_mismatch"] is True for r in rows),
                undecided=sum(r["interaction_mismatch"] is None for r in rows),
                overlap=gaps.count(0), distance=sum(gaps))


def evaluate(data):
    runners = data["runner_sha256"]
    images, labs = geo.references()
    require(set(runners) == set(ISO) and len(set(runners.values())) == len(ISO), "wrong runner set")
    require(data["equal_images"] == images and data["visits"] == geo.VISITS, "different visits")
    require(data["source"] == BASE and data["scope"] == geo.SCOPE and
            data["steps"] == geo.LIMIT and data["band"] == geo.BAND, "wrong scope")
    require(set(data["position_images"]) == set(vipos.STUDIES), "missing geometry")
    hashes = [h for pair in data["position_images"].values() for h in pair]
    require(len(set(hashes)) == len(hashes) == 4, "wrong position ROMs")
    for h in hashes + list(runners.values()):
        require(len(h) == 64 and bytes.fromhex(h).hex() == h, "malformed digest")
    iso = geo.rebuild(data["equal"], images, labs, runners)
    return iso["scores"], position(data["position"])


def summarize(scores, cells):
    return dict(equal={name: metrics(scores[name]) for name in ISO},
                position={name: Counter(c["verdict"] for c in cells if c["name"] == name) for name in POS})


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--build", type=Path, help="private report directory")
    cli.add_argument("--cells", action="store_true")
    args = cli.parse_args()
    record = build(args.build) if args.build else read(TOOL/"slots.json")
    scores, cells = evaluate(record)
    output = record if args.build else dict(equal=scores, position=cells) if args.cells else summarize(scores, cells)
    print(json.dumps(output, separators=(",", ":")))
