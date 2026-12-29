"""Reduce and check the fixed-input follow-up to the VI position crossover."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

import position_effects as primary
from position_matched import KINDS, PLAIN, compare, image_hash
from slot_replay import POS, TOOL, geo, read, require, vipos
import position_transfer as transfer
from vipos_qualification_images import canonical, pair

ARCHIVE = TOOL/"position-paired.json"


def images(kind):
    return {span: [image_hash(kind, name) for name in pair(study)]
            for span, study in vipos.STUDIES.items()}


def build(root):
    """Verify matched nonces in private evidence and retain only the measured series."""
    original = transfer.load_archive(transfer.ARCHIVE)
    runners = original["runner_sha256"]
    training = []
    rows = {kind: [] for kind in KINDS}
    used = set()
    for key in POS:
        runner = root/"bins"/key
        require(sha256(runner.read_bytes()).hexdigest() == runners[key], "wrong paired binary")
        for span, study in vipos.STUDIES.items():
            job = f"{key}-{span}"
            source, = (root/"tmp"/("qualified-"+job)).glob("*")
            training.append(read(source/"summary.json"))
            for kind in KINDS:
                out = root/"matched"/kind/job
                rows[kind].append(compare(kind, study, source, out, runner))
            tokens = [read(p)["nonce"] for p in source.glob("*/manifest.json")]
            require(len(tokens) == len(set(tokens)) == 12 and used.isdisjoint(tokens), "reused source input")
            used.update(tokens)
    def reduce(records, roms):
        return geo.reduce_inputs(records, roms, runners, vipos.STUDIES, vipos.contrast)
    require(reduce(training, original["position_images"]) == original["positions"], "wrong source batch")
    trials = {kind: reduce(rows[kind], images(kind)) for kind in KINDS}
    return dict(source=transfer.ARCHIVE_SHA, images={k: images(k) for k in KINDS}, trials=trials,
                digest=sha256(canonical(trials)).hexdigest())


def cells(report):
    require(set(report) == {"source", "images", "trials", "digest"} and report["source"] == transfer.ARCHIVE_SHA
            and report["images"] == {k: images(k) for k in KINDS}, "wrong paired panel")
    data = report["trials"]
    require(set(data) == set(KINDS) and sha256(canonical(data)).hexdigest() == report["digest"],
            "different paired data")
    original = transfer.load_archive(transfer.ARCHIVE)
    transfer.score(original)
    tables = [primary.limits(data[kind]) for kind in KINDS] + [primary.limits(original["positions"])]
    return primary.table(*tables)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--build", type=Path)
    args = cli.parse_args()
    report = build(args.build) if args.build else read(ARCHIVE)
    result = primary.score(cells(report))
    print(json.dumps(report if args.build else result, separators=(",", ":")))
