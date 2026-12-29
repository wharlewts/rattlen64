"""Offline VI position discovery with the clean-room emulator stub."""
from argparse import ArgumentParser
import json
from pathlib import Path
import secrets
import sys
import tempfile

from audit_pair import digest, require
from check_vipos import load
from run import LIMIT
from vipos import BAND, STUDIES, contrast, summarize
from viwidth_study import trial


def model(study, args):
    directory = Path(tempfile.mkdtemp(prefix=study.group+"-"))
    print(f"Evidence directory {directory}", file=sys.stderr, flush=True)
    runner = args.runner.resolve()
    runner_hash = digest(runner.read_bytes())
    names = (study.group, study.group+"-silent")
    images = {name: load(study.name, args.images / name) for name in names}
    require(images[names[0]] != images[names[1]], "duplicate VI observer images")
    profiles, used = {}, set()
    failed = False
    for mode in ("default", "pipeline"):
        profiles[mode] = {}
        for name, rom in images.items():
            meta = dict(profile=name, mode=mode, domain="I_boot", reset="warm" if args.warm else "cold",
                        memory_bytes=8 << 20, controllers="none", discovery=True, max_steps=LIMIT,
                        runner_sha256=runner_hash, rom_sha256=digest(rom))
            samples = []
            for i in range(args.repeat):
                nonce = secrets.randbits(64)
                while not nonce or nonce in used:
                    nonce = secrets.randbits(64)
                used.add(nonce)
                samples.append(trial(study, rom, runner, meta, nonce, directory/f"{mode}-{name}-{i}"))
            failed |= any(row["failures"] for row in samples)
            scores = contrast(study, samples) if mode == "pipeline" else []
            profiles[mode][name] = dict(**meta, samples=samples, contrasts=scores)
    outcome = summarize(study, profiles)
    if failed:
        outcome = "invalid controls"
    elif not args.warm:
        outcome = "diagnostic only"
    report = dict(profiles=profiles, unique_nonces=len(used), band=BAND, outcome=outcome,
                  unresolved_hardware_cells=4)
    (directory / "summary.json").write_text(json.dumps(report, indent=2)+"\n")
    return report, failed


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("span", choices=STUDIES)
    parser.add_argument("action", choices=("model",))
    parser.add_argument("runner", type=Path)
    parser.add_argument("images", type=Path)
    parser.add_argument("--warm", action="store_true")
    parser.add_argument("--repeat", type=int, choices=(1, 2, 3), default=1)
    args = parser.parse_args()
    report, failed = model(STUDIES[args.span], args)
    print(json.dumps(report, indent=2))
    raise SystemExit(int(failed))
