"""Capture one bounded software diagnostic after validating all C1 identities."""
import argparse
from pathlib import Path
import subprocess

from tools.commercial_inputs import validate_inputs
from tools.rom_runner.stalls import digest, read

LIMIT = 43_748_391


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("fleet", "roms", "identities", "baseline", "diagnostic", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    game = validate_inputs(args.fleet, args.roms, args.identities)["command_conquer_usa"]
    args.out.mkdir(mode=0o700)
    for budget in (20_000_000, LIMIT):
        for label, runner in (("baseline", args.baseline), ("trace", args.diagnostic)):
            path = args.out / f"{label}.{budget}"
            with path.open("xb") as stream:
                subprocess.run([runner, "--c1", game["rom"], game["pad"], str(budget),
                                str(game["tv"]), str(game["eeprom"])],
                               stdout=stream, timeout=300, check=True)
            if label == "baseline":
                read(path, budget, game)
            print(label, budget, digest(runner), digest(path), flush=True)


if __name__ == "__main__":
    main()
