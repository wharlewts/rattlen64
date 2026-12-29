"""Matched model inputs for the 240-pixel MB clock-phase-6 scheduler controls."""
from argparse import ArgumentParser
from pathlib import Path
import json

from position_loads import CORNERS, sources
from position_matched import image_hash
from slot_replay import TOOL, geo, require, read
from vipos_qualification import legs, read_leg
from vipos_qualification_images import digest
from viwidth_study import trial
from vipos import SPAN240
from position_replication import baseline

KEYS = ("MB106", "MB016", "MB006")
ARCHIVE = TOOL/"position-controls.json"


def panel(root, runner, key, corner, bundle=None):
    src, = (root/"tmp/qualified-MB116-240").glob("*")
    out = root/"controls"/key/corner
    runner = runner.resolve()
    runners = baseline()["runner_sha256"]
    require(digest(runner.read_bytes()) == runners[key], "different binary")
    if bundle:
        out.mkdir(parents=True)
    seen = set()
    vectors = {}
    series = {"pipeline": {}, "default": {}}
    for leg, base in legs(SPAN240, runners["MB116"]):
        manifest = read(src/leg/"manifest.json")
        token = manifest.pop("nonce")
        require(manifest == base, "different input panel")
        name = base["profile"]
        sha = base["rom_sha256"] if corner == "elf-observer" else image_hash(corner, name)
        meta = dict(base, runner_sha256=runners[key], rom_sha256=sha)
        if bundle:
            image = (bundle/(name+".z64")).read_bytes()
            require(digest(image) == sha, "wrong image")
            trial(SPAN240, image, runner, meta, int(token, 16), out/leg)
        require(read(out/leg/"manifest.json")["nonce"] == token, "unmatched challenge")
        sample = read_leg(SPAN240, out/leg, meta, seen)
        require(not sample["failures"], "invalid controls")
        observer = "silent" if name.endswith("-silent") else "normal"
        ref = geo.store(SPAN240, meta["mode"], sample, vectors)
        series[meta["mode"]].setdefault(observer, []).append(ref)
    return dict(series=series, vectors=vectors)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("key", choices=KEYS)
    cli.add_argument("corner", choices=CORNERS)
    cli.add_argument("--bundle", type=Path)
    args = cli.parse_args()
    data = panel(args.root, args.root/"bins"/args.key, args.key, args.corner, args.bundle)
    print(json.dumps(data, separators=(",", ":")))
