"""Vary the post-observer delay and check whether changes persist beyond dispatch zero."""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
from pathlib import Path

from audit_pair import digest, require
from check_spram import PADDED, Checker, matched, padding
import spram as study
import spref as ref
import spref_model as old

PANEL = study.HERE / "spram-carry-results.json"
PLAN = "5b449dfeae32c242407506f95a034f57ede1bbdc930a3227e1a43330fdc06b14"
KEYS = tuple(product(ref.PHASES, range(4), (False, True), range(15, 19), (False, True)))
COMMAND = study.COMMAND.replace("spram.py", "spram_carry.py")


def run(root, paths):
    images = ref.images(root, PADDED, matched)
    runners = dict(zip(ref.PHASES, paths, strict=True))
    for i, silent in product(range(8,24), (False, True)):
        padding(images[i%8, silent][0x1960:], images[i, silent][0x1960:], i//8)
    variants = []
    with ThreadPoolExecutor(4) as pool:
        for base in (0,8,16):
            jobs = list(pool.map(lambda k: old.execute(k, images, runners, base, PADDED), KEYS))
            hashes = [digest(images[i, s]) for i in range(base, base+8) for s in (False, True)]
            variants.append(dict(plan=study.PLAN, source=study.SOURCE, images=hashes, runs=jobs,
                                 runners=[digest(p.read_bytes()) for p in paths]))
    return dict(plan=PLAN, variants=variants)


def earlier():
    base = {}
    for r in old.read(old.FOLLOWUP, study.SOURCE)["runs"]:
        key = tuple(r["key"][:2])
        require(base.setdefault(key, r["issue"]) == r["issue"], "prior issue variation")
    return base


def score(doc):
    require(digest((study.HERE/"spram-carry-plan.md").read_bytes()) == doc["plan"] == PLAN,
            "wrong protocol")
    panels = doc["variants"]
    require(len(panels) == 3 and len({h for p in panels for h in p["images"]}) == 48,
            "incomplete padding variants")
    require(panels[0]["images"] == old.read(study.PANEL)["images"], "different zero-pad images")
    summaries = [study.score(p, KEYS, True) for p in panels]
    result = dict(scores=summaries, eligible=False)
    if any(any(s["gates"].values()) for s in summaries):
        return result
    templates = earlier()
    changes, changes_vs_base = Counter(), Counter()
    first_later = None
    for key, *records in zip(KEYS, *(p["runs"] for p in panels), strict=True):
        phase, panel, silent, ordinal, control = key
        for j, (before, *after) in enumerate(zip(templates[phase,panel],
                                                 *(r["issue"] for r in records), strict=True)):
            if len(set(after)) > 1:
                changes[f"{j}-{phase}-{study.NAMES[panel]}"] += 1
            for i, residue in enumerate(after):
                if residue != before:
                    changes_vs_base[f"{i}-{j}-{phase}-{study.NAMES[panel]}"] += 1
                    if j and first_later is None:
                        first_later = dict(key=key, pad=i, trial=j, old=before, new=residue)
    result.update(eligible=True, changes=changes, vs_template=changes_vs_base,
                  first_later=first_later, all_joint=all(s["advance"] for s in summaries),
                  all_conservative=all(s["conservative_pass"] for s in summaries))
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    cli = parser.add_subparsers(dest="command", required=True)
    build = cli.add_parser("build")
    for arg in ("root", "reference", "license"):
        build.add_argument(arg, type=Path)
    model = cli.add_parser("model")
    model.add_argument("root", type=Path)
    model.add_argument("runners", nargs=3, type=Path)
    cli.add_parser("score")
    args = parser.parse_args()
    with ref.registered(PADDED, Checker, COMMAND):
        if args.command == "build":
            ref.build(args.root.resolve(), args.reference.resolve(), args.license.resolve(), PADDED, matched)
        elif args.command == "model":
            encoded = old.queue.compact(run(args.root, [p.resolve() for p in args.runners]))
            score(json.loads(encoded))
            print(encoded)
        else:
            print(json.dumps(score(old.read(PANEL)), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
