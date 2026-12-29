"""Score refresh placement on historical equal spans and a paired model-only crossover."""
from argparse import ArgumentParser
from collections import Counter
from itertools import product
import json
from pathlib import Path

from audit_pair import digest, require
import position_effects as effects
import position_paired as paired
from position_loads import CORNERS, sources
from position_replication import baseline
from refresh_trials import SETS, image_set, replay
from slot_replay import POS, ROOT, TOOL, evaluate, geo, metrics, read, vipos
from vipos_qualification_images import canonical

PLAN = "35be82d89205e80886e581c09f83b1e01bec18b6e75e670ca7fbd40388b87082"
PATCH = "daf75d293c9efe8a11dd9cff0c670d53a7302cc53ebdb4824e9d068e180b26bd"
ARCHIVE = TOOL/"line-refresh.json"


def scope():
    plan = (ROOT/"docs/validation/refresh-placement.md").read_bytes().split(b"\n## Results", 1)[0]
    require(digest(plan) == PLAN and digest((TOOL/"line-refresh.patch").read_bytes()) == PATCH,
            "changed protocol or patch")
    images = {kind: {span: image_set(kind, span) for span in vipos.STUDIES} for kind in SETS}
    return dict(images=images, protocol=PLAN, patch=PATCH, parent=digest(paired.ARCHIVE.read_bytes()),
                reset=geo.SCOPE, visits=geo.VISITS, limit=geo.LIMIT)


def build(root, reference):
    names = {f"{g}-{k}-{s}" for g, k, s in product(SETS, POS, vipos.STUDIES)}
    require({p.name for p in (root/"jobs").iterdir()} == names, "job inventory mismatch")
    runners = {k: digest((root/"bins"/k).read_bytes()) for k in POS}
    meta = scope()
    groups, inputs, used = {}, {}, set()
    for g in SETS:
        rows = []
        for k, s in product(POS, vipos.STUDIES):
            prefix = "" if g == "equal" else "qualified-"
            old, = (reference/"tmp").glob(f"{prefix}{k}-{s}/*")
            result, tokens = replay(g, k, s, old, root/"jobs"/f"{g}-{k}-{s}", root/"bins"/k)
            key = (prefix, k, s)
            if key not in inputs:
                require(used.isdisjoint(tokens), "challenge collision between sources")
                used.update(tokens)
                inputs[key] = tokens
            require(tokens == inputs[key] and len(tokens) == 12, "changed crossover inputs")
            rows.append(result)
        studies = geo if g == "equal" else vipos
        groups[g] = geo.reduce_inputs(rows, meta["images"][g], runners, studies.STUDIES, studies.contrast)
    require(len(used) == 864, "reference challenge count")
    return dict(meta=meta, runners=runners, groups=groups, sha256=digest(canonical(groups)))


def visit_totals(scores, visit):
    counts = Counter(distance=0, overlap=0, wrong=0, undecided=0)
    for k in POS:
        cells = scores[k]["cells"]
        require(len(cells) == 8, "incomplete equal spans")
        metrics(scores[k])
        for cell in cells:
            item = cell["visits"][visit]
            gap = abs(item["gaps"][2])
            counts.update(distance=gap, overlap=int(gap == 0),
                          wrong=int(item["interaction_mismatch"] is True),
                          undecided=int(item["interaction_mismatch"] is None))
    return dict(counts)


def passes(before, after):
    return (after["distance"] < before["distance"] and after["overlap"] >= before["overlap"]
            and after["wrong"] <= before["wrong"] and after["undecided"] <= before["undecided"])


def compare_visits(new, runners):
    images, hardware = geo.references()
    previous, _ = evaluate(baseline())
    proposed = geo.rebuild(new, images, hardware, runners)["scores"]
    comparisons = {}
    for v in geo.VISITS:
        before, after = [visit_totals(s, v) for s in (previous, proposed)]
        pairs = {}
        for name in POS:
            for a, b in zip(previous[name]["cells"], proposed[name]["cells"], strict=True):
                key = (name, a["span"], a["observer"], a["cpu_bank"])
                require(key[1:] == (b["span"], b["observer"], b["cpu_bank"]), "different cell")
                old, current = a["visits"][v], b["visits"][v]
                pairs["/".join(map(str, key))] = [[r["gaps"][2], r["interaction_mismatch"]]
                                                   for r in (old, current)]
        comparisons[v] = dict(before=before, after=after, passed=passes(before, after), pairs=pairs)
    return comparisons


def terms(groups):
    columns = []
    for group in CORNERS:
        data = groups[group]
        refs = data["series"]["MB116"]["240"]["pipeline"]["silent"]
        rows = geo.recover(vipos.SPAN240, "pipeline", refs, data["vectors"], set())
        columns.append([r["visits"][4][3] for r in rows])
    return [d-c-b+a for a,b,c,d in zip(*columns, strict=True)]


def compare_positions(new):
    old = sources()
    original = effects.table(*(effects.limits(old[k]) for k in CORNERS))
    candidate = effects.table(*(effects.limits(new[k]) for k in CORNERS))
    before, after = map(effects.score, (original, candidate))
    changes = {"lost": [], "gained": []}
    for a, b in zip(original, candidate, strict=True):
        require(a["key"] == b["key"], "mismatched positions")
        for corner, prior in a["scores"].items():
            if prior != b["scores"][corner]:
                changes["lost" if prior else "gained"].append([corner, *a["key"]])
    contributions = terms(new)
    return dict(before=before, after=after, changes=changes, term_before=terms(old),
                term_after=contributions, smaller=all(abs(c) < 518 for c in contributions),
                threshold=after["focus"]["scores"]["elf_observer"], unresolved_silicon=576)


def score(doc):
    require(canonical(doc["meta"]) == canonical(scope()), "changed scope")
    runners = doc["runners"]
    require(set(runners) == set(POS) and len(set(runners.values())) == len(POS)
            and set(runners.values()).isdisjoint(baseline()["runner_sha256"].values())
            and all(len(s) == 64 and bytes.fromhex(s).hex() == s for s in runners.values()),
            "bad runners")
    groups = doc["groups"]
    require(set(groups) == set(SETS) and digest(canonical(groups)) == doc["sha256"], "invalid groups")
    visits = compare_visits(groups["equal"], runners)
    return dict(visits=visits, passed=all(v["passed"] for v in visits.values()),
                position=compare_positions(groups))


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--build", type=Path, nargs=2, metavar=("JOBS", "REFERENCE"))
    cli.add_argument("--pairs", action="store_true")
    args = cli.parse_args()
    doc = build(*args.build) if args.build else read(ARCHIVE)
    result = score(doc)
    if not args.pairs:
        for data in result["visits"].values():
            data.pop("pairs")
    print(json.dumps(doc if args.build else result, separators=(",", ":")))
