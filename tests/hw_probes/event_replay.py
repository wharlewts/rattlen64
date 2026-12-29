"""Verify matched offline slot timing using only changed words and step counts."""
from argparse import ArgumentParser
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from itertools import product
import json
import re
from pathlib import Path

from position_replication import FROZEN, baseline
from slot_replay import POS, TOOL, geo, metrics, position, read, require, vipos

EVIDENCE = TOOL / "event-replay.json"
TYPES = {"equal": geo, "position": vipos}


def reference(data, kind):
    ref = data[kind]
    series = {k: deepcopy(ref["series"][k]) for k in POS}
    used = {sig for v in series.values() for span in v.values() for mode in span.values()
            for rows in mode.values() for sig, _ in rows}
    return dict(series=series, vectors={k: ref["vectors"][k] for k in sorted(used)})


def locations():
    return product(POS, geo.STUDIES, geo.MODES, geo.OBSERVERS, range(3))


def entry(evidence, key):
    name, span, mode, observer, index = key
    return evidence["series"][name][span][mode][observer][index]


def build(path, bins):
    data = baseline()
    runners = {k: sha256((bins/("E"+k)).read_bytes()).hexdigest() for k in POS}
    doc = dict(frozen=FROZEN, runners=runners)
    for kind, study in TYPES.items():
        images = data["equal_images" if kind == "equal" else "position_images"]
        inputs = [read(path/f"{kind}-{k}-{span}"/"summary.json") for k, span in product(POS, study.STUDIES)]
        actual = geo.reduce_inputs(inputs, images, runners, study.STUDIES, study.contrast)
        ref = reference(data, kind)
        delta = [[*k, *entry(actual, k)] for k in locations() if entry(ref, k) != entry(actual, k)]
        vectors = {h: v for h, v in actual["vectors"].items() if h not in ref["vectors"]}
        doc[kind] = dict(delta=delta, vectors=vectors)
    return doc


def apply(data, kind, changes):
    evidence = reference(data, kind)
    allowed = set(locations())
    used = set()
    counts = Counter(words=0, steps=0, changed=0)
    for row in changes["delta"]:
        *key, digest, steps = row
        key = tuple(key)
        require(key in allowed and type(key[-1]) is int and key[2] == "pipeline", "bad or duplicate delta")
        allowed.remove(key)
        old = entry(evidence, key)
        require([digest, steps] != old and type(steps) is int, "empty or invalid change")
        counts["words"] += digest != old[0]
        counts["steps"] += steps != old[1]
        counts["changed"] += 1
        old[:] = [digest, steps]
        used.add(digest)
    require(used - evidence["vectors"].keys() == changes["vectors"].keys(), "wrong vector inventory")
    evidence["vectors"].update(changes["vectors"])
    keep = {entry(evidence, k)[0] for k in locations()}
    evidence["vectors"] = {h: evidence["vectors"][h] for h in keep}
    return evidence, counts


def verify(doc):
    base = baseline()
    runners = doc["runners"]
    require(doc["frozen"] == FROZEN and set(runners) == set(POS), "unpaired builds")
    require(len(set(runners.values())) == len(POS)
            and all(re.fullmatch("[0-9a-f]{64}", h) for h in runners.values())
            and not set(runners.values()) & set(base["runner_sha256"].values()), "bad runner hashes")
    equal, eq_count = apply(base, "equal", doc["equal"])
    shifted, pos_count = apply(base, "position", doc["position"])
    position(shifted)
    result = dict(equal=eq_count, position=pos_count)
    for name, evidence, ids in (("service", reference(base, "equal"), {n: base["runner_sha256"][n] for n in POS}),
                                ("event", equal, runners)):
        scores = geo.rebuild(evidence, *geo.references(), ids)["scores"]
        result[name] = {k: metrics(v) for k, v in scores.items()}
        result[name+"_total"] = {k: sum(m[k] for m in result[name].values()) for k in metrics(scores[POS[0]])}
    return result


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--build", nargs=2, type=Path, metavar=("REPORTS", "BINARIES"))
    args = cli.parse_args()
    doc = build(*args.build) if args.build else read(EVIDENCE)
    result = verify(doc)
    print(json.dumps(doc if args.build else result, separators=(",", ":")))
