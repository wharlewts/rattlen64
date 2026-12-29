"""Replay private packaged model challenges in the three other VI corners. Offline only."""
from argparse import ArgumentParser
from pathlib import Path

from audit_pair import digest, require
import check_vipos
import vipos_cross as cross
from vipos_qualification_images import canonical, pair, read
from vipos_qualification import legs, read_leg, verify
from vipos import BAND, STUDIES, contrast, summarize
from viwidth_study import trial

PLAIN = "stub-plain"
KINDS = (PLAIN, *cross.KINDS)


def image_hash(kind, name):
    return cross.PINS[name][2] if kind == PLAIN else cross.pins(kind, name)[2]


def compare(kind, study, source, out, runner, bundle=None):
    runner = runner.resolve(strict=True)
    identity = digest(runner.read_bytes())
    original = verify(study, source, identity)
    require(original["outcome"] != "invalid controls", "failed source controls")
    if bundle:
        out.mkdir()
        if kind == PLAIN:
            images = {name: check_vipos.load(study.name, bundle/name) for name in pair(study)}
        else:
            images = cross.load(kind, bundle)
    profiles = {"default": {}, "pipeline": {}}
    seen = set()
    for folder, base in legs(study, identity):
        name, mode = base["profile"], base["mode"]
        meta = dict(base, rom_sha256=image_hash(kind, name))
        challenge = read(source/folder/"manifest.json")["nonce"]
        if bundle:
            require(digest(images[name]) == meta["rom_sha256"] and digest(runner.read_bytes()) == identity,
                    "wrong image or binary")
            trial(study, images[name], runner, meta, int(challenge, 16), out/folder)
        require(read(out/folder/"manifest.json")["nonce"] == challenge, "unpaired model input")
        sample = read_leg(study, out/folder, meta, seen)
        require(not sample["failures"], "failed paired control")
        profiles[mode].setdefault(name, dict(**meta, samples=[], contrasts=[]))["samples"].append(sample)
    for panel in profiles["pipeline"].values():
        panel["contrasts"] = contrast(study, panel["samples"])
    report = dict(profiles=profiles, unique_nonces=len(seen), band=BAND,
                  outcome=summarize(study, profiles), unresolved_hardware_cells=4)
    if bundle:
        (out/"summary.json").write_bytes(canonical(report)+b"\n")
    require(canonical(report) == canonical(read(out/"summary.json")), "changed paired report")
    return report


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("kind", choices=KINDS)
    cli.add_argument("span", choices=STUDIES)
    cli.add_argument("runner", type=Path)
    cli.add_argument("source", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("--bundle", type=Path, help="run into a new directory instead of verifying")
    args = cli.parse_args()
    compare(args.kind, STUDIES[args.span], args.source, args.out, args.runner, args.bundle)
