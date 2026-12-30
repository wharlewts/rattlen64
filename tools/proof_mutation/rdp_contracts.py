"""Rebuild earlier RDP source from added postconditions and verify both panels."""
import argparse
from collections import Counter
import json
from pathlib import Path
import shutil
import sys
import tempfile

import mutate
from rdp_transfer import plan as transfer
from rdp_transfer_check import HERE, check_witness, release, relocation
from replay_sample import relocate

# Zero-based half-open ranges in the respective newer source. A digest of
# every complete tree is checked after deletion, including unrelated files.
FOLLOWUP = {"cmd": [(139, 140), (308, 310)], "mmio": [(142, 146), (212, 218)]}
INITIAL = {"cmd": [(138, 139), (159, 160), (177, 178), (198, 199), (220, 235),
                   (275, 276), (301, 307)], "lib": [(163, 164)], "mmio": [(202, 208)]}


def require(condition, why):
    if not condition:
        raise ValueError(why)


def previous(src, dst, ranges):
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("target"))
    for module, intervals in ranges.items():
        file = dst / "rdp/src" / (module+".rt")
        lines = file.read_text().splitlines(True)
        for start, stop in reversed(intervals):
            removed = lines[start:stop]
            require(len(removed) == stop-start and all(line.strip().startswith("ensures { ")
                    and line.strip().endswith(" }") for line in removed), "outside an added postcondition")
            del lines[start:stop]
        file.write_text("".join(lines))
    return dst


def checked(plan, rows):
    results = mutate.checked_results(plan, map(json.dumps, rows))
    for base in ("base-n64", "base-history"):
        require(results.pop(base)["verdict"] == "survived", "unmodified proof failed")
    return {name: row["verdict"] for name, row in results.items()}


def verify(crates, out):
    # Replay the historical RDP panels on the exact pre-Repeat sources.
    sys.path.insert(0, str(HERE.parent / "lw_sw_witness"))
    from prove_repeat_lw import EXTENDED, PRESERVED, MASKED, SILICON_FIXES, M1_STRICT_WAVE2, FULL_100PCT_CONTRACTS, WAVE3_SILICON_TIER1_MUT, WAVE4, WAVE4_HARDENED, WAVE5, sources, tree_digest
    if tree_digest(crates) in (EXTENDED, PRESERVED, MASKED, SILICON_FIXES, M1_STRICT_WAVE2, FULL_100PCT_CONTRACTS, WAVE3_SILICON_TIER1_MUT, WAVE4, WAVE4_HARDENED, WAVE5):
        require(crates.name == "crates", "unexpected crate root")
        crates, _ = sources(out / "before-repeat", crates.parent)
    candidate = previous(crates, out/"candidate", FOLLOWUP)
    baseline = previous(candidate, out/"release", INITIAL)
    source = HERE/"new-holdout-after.json"
    original = json.loads(source.read_bytes())
    require(mutate.digest(baseline) == original["crates_sha256"] == release()["crates_sha256"],
            "different original source")
    old = [json.loads(line) for line in source.with_suffix(".jsonl").read_text().splitlines()]
    doc = json.loads((HERE/"rdp-panels.json").read_bytes())
    require(set(doc) == {"release", "candidate", "final"}, "wrong source versions")
    results = {}
    for name, tree in (("release", baseline), ("candidate", candidate), ("final", crates)):
        run = doc[name]
        fields = {"tree", "transfer"}
        if name != "release":
            fields.add("historical")
        require(set(run) == fields, "wrong worker panel inventory")
        plan = transfer(tree)
        relocation(plan)
        require(run["tree"] == plan["crates_sha256"], "source drift")
        check_witness(plan, json.loads((HERE/f"rdp-transfer-{name}-witness.json").read_bytes()))
        prior = original if name == "release" else relocate(baseline, tree, source)
        historic = old if name == "release" else run["historical"]
        results[name] = dict(historical=checked(prior, historic),
                             transfer=checked(plan, run["transfer"]))
    return results


def summarize(results):
    return {k: {panel: Counter(vals.values()) for panel, vals in row.items()}
            for k, row in results.items()}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--crates", type=Path, default=HERE.parents[1]/"crates")
    cli.add_argument("--out", type=Path, help="retain reconstructed trees in a new directory")
    args = cli.parse_args()
    if args.out:
        args.out.mkdir()
        results = verify(args.crates, args.out)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            results = verify(args.crates, Path(tmp))
    print(json.dumps(summarize(results), indent=2))
