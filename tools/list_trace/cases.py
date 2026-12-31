"""Run the local C1 pair and the two recorded 6102 boot controls."""
from concurrent.futures import ThreadPoolExecutor
import json
import subprocess

from instrument import HERE  # Load the local diagnostic modules first.
from replay import EMPTY, MARIO, NAMCO
from receipt import MANIFEST, CLASSIFIER, digest, require

CASES = {
    "original": ("battletanx_usa",
                 "c5b7cf3523de025e3f18e2c8df2deb0eced5613e7c46cb8c6c5a4f22644ead3f", EMPTY),
    "assault": ("battletanx_global_assault_usa",
                "88268ce770ff39f2ca839848b842c87866df6c5ddaf775f180b2522c18ff6221", EMPTY),
    "neutral": NAMCO,
    "control": MARIO,
}


def inputs(fleet, roms):
    manifest = fleet / "results_317.json"
    require(digest(manifest) == MANIFEST and digest(fleet / "run_fleet.py") == CLASSIFIER,
            "frozen C1 data changed")
    rows = json.loads(manifest.read_bytes())["games"]
    games = {row["slug"]: row for row in rows}
    require(len(games) == len(rows) == 317, "incomplete C1 inventory")
    paths = {}
    for key, (slug, image, buttons) in CASES.items():
        row = games[slug]
        rom = roms / row["filename"]
        pad = (fleet.parent / "tas_full_library/inputs" / (slug + ".pad")
               if row["source"] == "tas" else fleet / "empty.pad")
        require(row["cic"] == "CIC-6102" and digest(rom) == image and digest(pad) == buttons,
                "wrong image or pad")
        paths[key] = rom, pad
    return paths


def run(runner, out, paths):
    out.mkdir(mode=0o700)

    def execute(key):
        rom, pad = paths[key]
        raw, log = (out / f"{key}.{ext}" for ext in ("raw", "log"))
        with log.open("xb") as stream:
            subprocess.run([runner, rom, raw, "--full", pad], stdout=stream,
                           check=True, timeout=1200)
        require(log.read_bytes().endswith(b"DONE\n"), "incomplete run")

    with ThreadPoolExecutor(max_workers=len(paths)) as workers:
        list(workers.map(execute, paths))
