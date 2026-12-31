"""Reproduce the additional observations in a fresh private directory."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess

from tools.commercial_inputs import validate_inputs
from tools.late_progress.report import BUDGETS, CONTROLS, HERE, SUBJECTS, verify
from tools.rom_runner.stalls import analyze
from tools.rom_runner.c1 import require


def pulse(stamp):
    # VI index stamp is held during the first interval after the stamped edge.
    return b"".join((0x10000000 if i >= stamp and ((i - stamp) // 30) % 2 == 0 else 0)
                    .to_bytes(4, "big") for i in range(10_000))


def launch(runner, dest, game, budget, *, pad=None, ee=None, extra=()):
    cmd = [runner.resolve(), "--c1", game["rom"], pad or game["pad"], str(budget),
           str(game["tv"]), str(ee or game["eeprom"]), *map(str, extra)]
    with dest.open("xb") as log:
        subprocess.run(cmd, stdout=log, check=True, timeout=1800)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("runner", "fleet", "roms", "identities", "panel", "out"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--workers", type=int, choices=[1, 2], default=1)
    args = parser.parse_args()
    require(not args.out.resolve().is_relative_to(HERE.parents[1]), "use a private directory")
    games = validate_inputs(args.fleet, args.roms, args.identities)
    expected = json.loads((HERE / "reference.json").read_text())
    args.out.mkdir(mode=0o700)
    targets = SUBJECTS + CONTROLS
    for slug in targets:
        analyze(slug, games[slug], args.panel)

    def run(slug):
        name = f"{slug}.{budget}"
        launch(args.runner, args.out / name, games[slug], budget)

    with ThreadPoolExecutor(args.workers) as pool:
        for budget in BUDGETS:
            list(pool.map(run, targets))
    print(json.dumps(verify(args.panel, args.out, expected), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
