"""Replay a frozen warm model job on a binary with a separate refresh deadline."""
from argparse import ArgumentParser
from pathlib import Path

from audit_pair import digest, require, read
from position_loads import CORNERS
from position_matched import image_hash
from position_replication import baseline
from slot_replay import geo, POS, vipos
from vipos_qualification import legs, read_leg
from viwidth_study import trial

SETS = ("equal", *CORNERS)


def image_set(group, span):
    if group == "equal":
        return baseline()["equal_images"][span]
    pins = dict((m["profile"], m["rom_sha256"]) for _, m in legs(vipos.STUDIES[span], "0"*64))
    return [sha if group == "elf-observer" else image_hash(group, name) for name, sha in pins.items()]


def bundle(group, span):
    if group == "equal":
        return Path("obs-viiso"+span)
    if group == "elf-observer":
        return Path("vipos"+span)
    return Path("positions") if group == "stub-plain" else Path("cross")/group


def replay(group, key, span, source, out, runner, folder=None):
    require(group in SETS and key in POS and span in vipos.STUDIES, "bad job")
    study = (geo if group == "equal" else vipos).STUDIES[span]
    old = baseline()["runner_sha256"][key]
    new = digest(runner.read_bytes())
    require(old != new, "unchanged runner")
    if folder is not None:
        out.mkdir()
    hashes = image_set(group, span)
    panels = {"default": {}, "pipeline": {}}
    tokens = set()
    for leg, meta in legs(vipos.STUDIES[span], old):
        silent = meta["profile"].endswith("-silent")
        name = study.group + ("-silent" if silent else "")
        if group == "equal":
            meta = dict(meta, profile=name, rom_sha256=hashes[silent])
            leg = leg.replace("vipos", "viiso")
        pre = read(source/leg/"manifest.json")
        token = pre.pop("nonce")
        require(pre == meta, "wrong reference manifest")
        target = dict(meta, runner_sha256=new, rom_sha256=hashes[silent])
        dest = out/leg
        if folder is not None:
            image = (folder/(name+".z64")).read_bytes()
            require(digest(image) == hashes[silent] and digest(runner.read_bytes()) == new,
                    "different binary or image")
            trial(study, image, runner, target, int(token, 16), dest)
        require(read(dest/"manifest.json")["nonce"] == token, "challenge changed")
        sample = read_leg(study, dest, target, tokens)
        require(not sample["failures"], "failed control")
        panel = panels[meta["mode"]].setdefault(name, dict(**target, samples=[], contrasts=[]))
        panel["samples"].append(sample)
    contrast = geo.contrast if group == "equal" else vipos.contrast
    for panel in panels["pipeline"].values():
        panel["contrasts"] = contrast(study, panel["samples"])
    return dict(profiles=panels, unique_nonces=len(tokens)), tokens


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("group", choices=SETS)
    cli.add_argument("key", choices=POS)
    cli.add_argument("span", choices=vipos.STUDIES)
    args = cli.parse_args()
    group, key, span = args.group, args.key, args.span
    prefix = "" if group == "equal" else "qualified-"
    source, = Path("tmp").glob(f"{prefix}{key}-{span}/*")
    job = f"{group}-{key}-{span}"
    replay(group, key, span, source, Path("jobs")/job, Path("bins")/key, bundle(group, span))
    print(job)
