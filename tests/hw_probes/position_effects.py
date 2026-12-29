"""Separate boot and payload effects over the four measured VI position panels."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

import position_replication as replication
import position_transfer as transfer
from slot_replay import POS, TOOL, geo, position, read, require, vipos
from vipos_cross import KINDS, STUB, ELF, pair, pins, canonical

PLAN = TOOL.parents[1] / "docs/validation/position-cross.md"
FROZEN = "55c011050b628219f27e7261cc043a5ae6a6795eff4c866c18605ef398fbb79b"
ARCHIVE = TOOL / "position-cross.json"


def scope():
    prefix = PLAN.read_bytes().split(b"\n## Results", 1)[0]
    require(sha256(prefix).hexdigest() == FROZEN, "different crossover plan")
    images = {kind: {span: [pins(kind, name)[2] for name in pair(study)]
                     for span, study in vipos.STUDIES.items()} for kind in KINDS}
    return dict(plan=FROZEN, images=images, parent=transfer.scope())


def build(folder):
    meta = scope()
    trials = {}
    for kind in KINDS:
        files = [folder/kind/f"{key}-{span}.json" for key in POS for span in vipos.STUDIES]
        require(set(files) == set((folder/kind).glob("*.json")), "wrong panel files")
        rows = list(map(read, files))
        for row, study in zip(rows, list(vipos.STUDIES.values()) * len(POS), strict=True):
            require(row["band"] == geo.BAND and row["unresolved_hardware_cells"] == 4
                    and row["outcome"] == vipos.summarize(study, row["profiles"]), "stale result")
        trials[kind] = geo.reduce_inputs(rows, meta["images"][kind], meta["parent"]["runner_sha256"],
                                         vipos.STUDIES, vipos.contrast)
    return dict(meta=meta, trials=trials, digest=sha256(canonical(trials)).hexdigest())


def subtract(left, right):
    return [left[0]-right[1], left[1]-right[0]]


def effects(a, b, c, d):
    plain, observer = subtract(c, a), subtract(d, b)
    return dict(boot_plain=plain, boot_observer=observer, payload_stub=subtract(b, a),
                payload_elf=subtract(d, c), interaction=subtract(observer, plain))


def limits(*batches):
    tables = [{transfer.identity(row): row["bounds"] for row in position(data)} for data in batches]
    require(all(len(t) == 144 and t.keys() == tables[0].keys() for t in tables), "cell mismatch")
    return {k: [min(t[k][0] for t in tables), max(t[k][1] for t in tables)] for k in tables[0]}


def cells(report):
    require(set(report) == {"meta", "trials", "digest"} and canonical(report["meta"]) == canonical(scope()),
            "different crossover identity")
    data = report["trials"]
    require(set(data) == set(KINDS) and sha256(canonical(data)).hexdigest() == report["digest"],
            "different trial data")
    repeat = read(replication.REPEAT)
    replication.score(repeat)
    first, second = map(transfer.load_archive, (transfer.ARCHIVE, transfer.REPEAT))
    for batch in (first, second):
        transfer.score(batch)
    a = limits(replication.baseline()["position"], repeat["positions"])
    b, c = limits(data[STUB]), limits(data[ELF])
    d = limits(first["positions"], second["positions"])
    return table(a, b, c, d)


def table(a, b, c, d):
    result = []
    for key in sorted(a):
        corners = dict(stub_plain=a[key], stub_observer=b[key], elf_plain=c[key], elf_observer=d[key])
        scores = {k: replication.classify(key[0][0], key[1], *v) for k, v in corners.items()}
        result.append(dict(key=key, corners=corners, scores=scores, effects=effects(a[key], b[key], c[key], d[key])))
    return result


def score(rows):
    corners = {}
    for k in rows[0]["corners"]:
        misses = [r["key"] for r in rows if r["scores"][k] is False]
        hits = sum(r["scores"][k] is True for r in rows)
        require(hits + len(misses) == 120, "wrong scored scope")
        corners[k] = dict(hits=hits, misses=misses, unscored=24)
    counts = {}
    for k in rows[0]["effects"]:
        pairs = [r["effects"][k] for r in rows]
        counts[k] = dict(positive=sum(lo > 0 for lo, hi in pairs), negative=sum(hi < 0 for lo, hi in pairs),
                         touches_zero=sum(lo <= 0 <= hi for lo, hi in pairs))
    focus, = [r for r in rows if r["key"] == ("MB116", "240", "silent", 2)]
    return dict(corners=corners, effects=counts, focus=focus, unresolved_hardware=len(rows))


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    options = cli.add_mutually_exclusive_group()
    options.add_argument("--build", type=Path)
    options.add_argument("--cells", action="store_true")
    args = cli.parse_args()
    doc = build(args.build) if args.build else read(ARCHIVE)
    rows = cells(doc)
    summary = score(rows)
    print(json.dumps(doc if args.build else rows if args.cells else summary, separators=(",", ":")))
