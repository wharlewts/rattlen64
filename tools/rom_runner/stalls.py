"""Replay or verify the fixed historical C1 panel. This subset cannot close C1."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from tools.commercial_inputs import CLASSIFIER, IDENTITIES, MANIFEST, classify, validate_inputs
from tools.rom_runner.c1 import parse, require
from tools.rom_runner.checkpoint import CONTROL, FULL, compare_prefix

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools/verify_cleanroom"))
from replay_core import tree_digest

BUDGETS = (CONTROL, FULL)
CLEAN = "Running Cleanly"
CONTROL_LOGS = {
    "command_conquer_usa": "08f048c41c372371b73da542128bbfca36a53747c0b8a2448dfce4892e5c875e",
    "super_mario_64": "6a7e99c3599f4107a841443f5a69ef52f1515a1d41e41f2259fe4d0c8b780fe2",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def provenance(runner):
    sources = [HERE / name for name in ("src/main.rt", "src/c1.rt", "Rattle.json",
                                         "c1.py", "checkpoint.py", "stalls.py")]
    return dict(mode="default", handoff="synthetic IPL3 8 MiB", scope="subset",
                release="open", controller_mask=1, oracle="software", manifest=MANIFEST,
                classifier=CLASSIFIER, identities=IDENTITIES, binary=digest(runner),
                crates=tree_digest(ROOT / "crates"),
                sources={str(p.relative_to(ROOT)): digest(p) for p in sources},
                validator=digest(Path(sys.modules[validate_inputs.__module__].__file__)))


def panel(games):
    controls = CONTROL_LOGS.keys()
    selected = {s: g for s, g in games.items() if g["wave4"] or s in controls}
    require(len(selected) == 42 and controls <= selected.keys(), "incomplete panel")
    return selected


def run(runner, out, games, workers):
    out.mkdir(mode=0o700)

    def execute(slug):
        game = games[slug]
        path = out / f"{slug}.{budget}"
        with path.open("xb") as log:
            subprocess.run([runner, "--c1", game["rom"], game["pad"], str(budget),
                            str(game["tv"]), str(game["eeprom"])],
                           stdout=log, check=True, timeout=1800)
        read(path, budget, game)

    with ThreadPoolExecutor(workers) as pool:
        for budget in BUDGETS:
            list(pool.map(execute, games))


def read(path, budget, game):
    row = parse(path, budget, game["tv"], game["eeprom"], game["pad_size"])
    require(row["cic_seed"] == game["cic_seed"], "wrong CIC seed")
    return dict(row, cic=game["cic"])


def score(row, previous):
    status = classify(row)
    active = row["vi"] > 100 and row["sp_tasks_run"] > 0
    rendered = active and row["rdp_cmds"] > 0
    clean = rendered and not row["stall"] and row["exc0"] <= 10**6
    require(clean == (status == CLEAN), "classifier disagreement")
    return dict(status=status, active=active, clean=clean,
                strict=rendered and row["unique_fb_crcs"] >= 2,
                regression=previous == CLEAN and not clean,
                unconfirmed=row["exc0"] - row["confirmed"])


def progress(row):
    previous, changes = {}, {}
    for current in row["windows"]:
        for name in ("sp_tasks_run", "rdp_cmds", "commands", "ctrl_polls"):
            if current[name] > previous.get(name, 0):
                changes[name] = [previous.get("cycles", 0), current["cycles"]]
        if current["exc0"] > 10**6 and previous.get("exc0", 0) <= 10**6:
            changes["legacy_threshold"] = [previous.get("cycles", 0), current["cycles"]]
        previous = current
    return changes


def analyze(slug, game, out):
    short, full = [read(out / f"{slug}.{b}", b, game) for b in BUDGETS]
    compare_prefix(short, full, game["pad_size"])
    short["log"], full["log"] = [digest(out / f"{slug}.{b}") for b in BUDGETS]
    previous = game["wave5"] or game["wave4"] or game["original"]
    return dict(previous=previous["status"], original_log=previous.get("log_sha256", CONTROL_LOGS.get(slug)),
                progress=progress(full),
                rom=game["rom_sha256"], pad=game["pad_sha256"], tv=game["tv"],
                eeprom=game["eeprom"], pad_size=game["pad_size"], short=short, full=full,
                **score(full, previous["status"]))


def verify(path, report, write=False):
    encoded = json.dumps(report, sort_keys=True, separators=(",", ":")).encode() + b"\n"
    if write:
        with path.open("xb") as dest:
            dest.write(encoded)
    require(path.read_bytes() == encoded, "C1 receipt mismatch")
    print("subset", len(report["rows"]), digest(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("runner", "fleet", "roms", "identities", "out"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--workers", type=int, default=1, choices=range(1, 13))
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    args.runner = args.runner.resolve(strict=True)
    games = panel(validate_inputs(args.fleet, args.roms, args.identities))
    before = provenance(args.runner)
    if args.run:
        run(args.runner, args.out, games, args.workers)
        require(before == provenance(args.runner), "runner or source changed")
        require(games == panel(validate_inputs(args.fleet, args.roms, args.identities)),
                "input changed")
    for slug, expected in CONTROL_LOGS.items():
        root = args.fleet if games[slug]["source"] != "tas" else args.fleet.parent / "tas_full_library"
        require(digest(root / "logs" / f"{slug}.jsonl") == expected, "control log changed")
    rows = {s: analyze(s, g, args.out) for s, g in games.items()}
    verify(args.out / "subset.json", dict(provenance=before, rows=rows), args.run)
    print("regressions", sorted(s for s, r in rows.items() if r["regression"]))


if __name__ == "__main__":
    main()
