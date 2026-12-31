"""Freeze one bounded, non-scoring diagnostic cohort and compare frozen C1 windows."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

from tools.commercial_inputs import validate_inputs
from tools.commercial_sweep import digest, encoded, identity, require, tree_digest
from tools.rom_runner.stalls import BUDGETS, analyze, panel

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CASES = (
    "nightmare_creatures_usa", "gt64_championship_edition_usa", "super_mario_64",
    "donald_duck_goin_quackers_usa_en_fr_de_es_it",
    "donald_duck_quack_attack_europe_en_fr_de_es_it",
    "rayman_2_the_great_escape_usa_en_fr_de_es_it",
    "body_harvest_usa", "rat_attack_usa_en_fr_de_es_it_nl", "legend_of_zelda_ocarina_of_time",
)
PANEL = "d1f29d6e7ec86c7f43a51a44b5d646c8769cfe2b973068f765291c803a8fc5ba"
PLAN = "f8e34e57774f3c25fbb62b75ec0d101e8dac45a50723b74f801930f73fb2e456"
EVENTS = (b"SP ", b"USE ", b"POLL ", b"PIF ", b"READS ")


def closure(root):
    hashes = {}
    for folder in ("crates", "tools/rom_runner"):
        for p in (root / folder).rglob("*"):
            rel = p.relative_to(root)
            if "target" not in rel.parts and p.is_file() and (
                    p.suffix in (".rt", ".antt") or p.name in ("Rattle.json", "maraca.toml")):
                hashes[str(rel)] = digest(p)
    return hashlib.sha256(encoded(hashes)).hexdigest()


def validators(root=ROOT):
    files = ("rom_runner/c1.py", "rom_runner/checkpoint.py", "rom_runner/stalls.py",
             "commercial_inputs/__init__.py", "commercial_sweep/__init__.py",
             "verify_cleanroom/replay_core.py", "verify_cleanroom/audit_proofs.py",
             "boot_trace/prepare.py", "save_trace/stage.py")
    return {name: digest(root / "tools" / name) for name in files}


def freeze(args):
    subset = args.panel / "subset.json"
    require(digest(args.plan) == PLAN and digest(subset) == PANEL, "unexpected source receipts")
    games = validate_inputs(args.fleet, args.roms, args.identities)
    plan = json.loads(args.plan.read_bytes())
    require(plan["cases"] == {s: identity(g) for s, g in games.items()}, "plan mismatch")
    reference = json.loads(subset.read_bytes())
    require(tree_digest(ROOT / "crates") == reference["provenance"]["crates"], "console mismatch")
    for slug in CASES:
        require(analyze(slug, panel(games)[slug], args.panel) == reference["rows"][slug],
                "reference case mismatch")
    return games, dict(validators=validators(), plan=PLAN, panel=PANEL, ordinary=closure(ROOT), diagnostic=closure(args.build),
                       runner=digest(args.runner), budgets=BUDGETS, cases=CASES,
                       protocol={s: digest(HERE / s) for s in ("run.py", "stage.py", "observe.rt", "step.rt", "summary.py")},
                       command="--c1 ROM PAD CYCLES TV EEPROM", oracle="software", scoring=False)


def compare(trace, reference):
    with trace.open("rb") as stream:
        observed = b"".join(row for row in stream if not row.startswith(EVENTS))
    require(observed == reference.read_bytes(), "ordinary C1 output differs")


def execute(args, games):
    def one(slug):
        g = games[slug]
        path = args.out / f"{slug}.{budget}"
        with path.open("xb") as log:
            subprocess.run([args.runner, "--c1", g["rom"], g["pad"], str(budget),
                            str(g["tv"]), str(g["eeprom"])], stdout=log, check=True, timeout=2400)
        compare(path, args.panel / path.name)
        print(path.name, digest(path), flush=True)

    with ThreadPoolExecutor(2) as pool:
        for budget in BUDGETS:
            list(pool.map(one, CASES))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("fleet", "roms", "identities", "plan", "panel", "build", "runner", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    games, frozen = freeze(args)
    args.out.mkdir(mode=0o700)
    path = args.out / "freeze.json"
    with path.open("xb") as out:
        out.write(encoded(frozen))
    print("freeze", digest(path), flush=True)
    execute(args, games)
    require(freeze(args)[1] == frozen and path.read_bytes() == encoded(frozen), "changed during run")


if __name__ == "__main__":
    main()
