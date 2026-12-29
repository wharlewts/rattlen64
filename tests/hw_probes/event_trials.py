"""Offline matched replay of an existing geometry job on one alternative binary."""
from argparse import ArgumentParser
from pathlib import Path
import json

from audit_pair import digest, read, require
import check_vipos
from run import LIMIT
import viiso
from viiso_study import load_image
from viwidth_study import trial
import vipos


def matched(study, position, runner, images, old, out):
    require(out.resolve() != old.resolve(), "need a new output directory")
    out.mkdir()
    baseline = read(old/"summary.json")
    sha = digest(runner.read_bytes())
    used = set()
    profiles = {}
    for mode in ("default", "pipeline"):
        profiles[mode] = {}
        for name in (study.group, study.group+"-silent"):
            rom = check_vipos.load(study.name, images/name) if position else load_image(study, images, name, True)
            original = baseline["profiles"][mode][name]
            meta = dict(profile=name, mode=mode, domain="I_boot", reset="warm", memory_bytes=8 << 20,
                        controllers="none", discovery=True, max_steps=LIMIT, rom_sha256=digest(rom),
                        runner_sha256=original["runner_sha256"])
            require(all(original[k] == v for k, v in meta.items()), "wrong input scope")
            samples = []
            for idx in range(3):
                suffix = f"{mode}-{name}-{idx}"
                manifest = read(old/suffix/"manifest.json")
                nonce = int(manifest.pop("nonce"), 16)
                require(0 < nonce < 2**64 and nonce not in used and manifest == meta, "invalid paired manifest")
                used.add(nonce)
                paired = dict(meta, runner_sha256=sha)
                samples.append(trial(study, rom, runner, paired, nonce, out/suffix))
            scores = (vipos if position else viiso).contrast(study, samples) if mode == "pipeline" else []
            profiles[mode][name] = dict(**paired, samples=samples, contrasts=scores)
    result = dict(profiles=profiles, unique_nonces=len(used))
    if position:
        result.update(outcome=vipos.summarize(study, profiles), band=vipos.BAND, unresolved_hardware_cells=4)
    (out/"summary.json").write_text(json.dumps(result, indent=2)+"\n")
    return any(r["failures"] for m in profiles.values() for p in m.values() for r in p["samples"])


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("span", choices=("160", "240"))
    cli.add_argument("--position", action="store_true")
    for arg in ("runner", "images", "old", "out"):
        cli.add_argument(arg, type=Path)
    args = cli.parse_args()
    study = (vipos if args.position else viiso).STUDIES[args.span]
    raise SystemExit(int(matched(study, args.position, args.runner.resolve(), args.images, args.old, args.out)))
