"""Check the local Namco discriminator and active control, preserving the C1 gate."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

from stage import HERE, stage
from timeline import analyze
from receipt import (CLASSIFIER, MANIFEST, ROOT, build_hash, check, digest, frame_crcs,
                     require, tree_digest, unique)

EMPTY = hashlib.sha256(b"").hexdigest()
NAMCO = ("namco_museum_64_usa", "f62aa0a6de87c0d1a3a862bccea0c1be377112accf421e525c0b3752ae85eca9", EMPTY)
MARIO = ("super_mario_64", "17ce077343c6133f8c9f2d6d6d9a4ab62c8cd2aa57c40aea1f490b4c8bb21d91",
         "bf0239129145d4173874b7c1d2b8a38d7a8b66a0a98cc84c81b6b16736846c06")
CASES = {"neutral": NAMCO, "start": NAMCO, "control": MARIO}


def inputs(fleet, roms):
    manifest = fleet / "results_317.json"
    require(digest(manifest) == MANIFEST and digest(fleet / "run_fleet.py") == CLASSIFIER,
            "C1 manifest or classifier drift")
    rows = json.loads(manifest.read_bytes())["games"]
    games = {r["slug"]: r for r in rows}
    require(len(games) == len(rows) == 317, "incomplete or repeated C1 identities")
    paths = {}
    for key, (slug, rom_hash, pad_hash) in CASES.items():
        row = games[slug]
        rom = roms / row["filename"]
        pad = (fleet.parent / "tas_full_library/inputs" / (slug + ".pad")
               if row["source"] == "tas" else fleet / "empty.pad")
        require(row["cic"] == "CIC-6102" and digest(rom) == rom_hash
                and digest(pad) == pad_hash, "wrong boot inputs")
        paths[key] = rom, pad
    return paths


def score(key, lines, samples):
    require(len(lines) >= 17 and lines[0] == "BOOT 8388608 1 63 1" and lines[-1] == "DONE",
            "wrong setup or incomplete run")
    number = r"(?:0|[1-9][0-9]*)"
    require(re.fullmatch(rf"PULSE {str(key == 'start').lower()} {number}", lines[-2]),
            "unexpected stimulus")
    pulse_polls = int(lines[-2].split()[2])
    lines = lines[:-2] + lines[-1:]
    require(re.fullmatch(rf"COUNTS(?: {number}){{3}} (?:true|false)", lines[-2]), "invalid counts")
    require(all(re.fullmatch(rf"TAIL {step} [0-9A-F]{{8}}", line)
                for step, line in enumerate(lines[1:10], 19_999_992)), "missing tail")
    states = [lines[10].split(), lines[-3].split()]
    for state in (lines[10], lines[-3]):
        require(re.fullmatch(rf"STATE {number} [0-9A-F]{{8}}(?: {number}){{5}} [0-9A-F]{{8}}",
                             state), "invalid state")
    require(states[0][1] == "20000000" and lines[9].split()[2] == states[0][2], "bad checkpoint")
    for line in lines[11:-3]:
        require(re.fullmatch(rf"(?:FRAME|LAST) {number} {number} (?:[0-9A-F]{{8}}|NONE)", line),
                "invalid frame")
    require(all(line.startswith("FRAME ") for line in lines[11:-4]), "misplaced final frame")
    frames = frame_crcs(lines, states)
    _, steps, pc, vi, sp, dp, commands, polls, _ = states[1]
    steps, vi, sp, dp, polls = map(int, (steps, vi, sp, dp, polls))
    require(steps == 10**9 and vi < 10000, "unexpected C1 horizon")
    require(all(int(states[0][i]) <= int(states[1][i]) for i in range(3, 8)), "counter regression")
    _, count, consumed, exc0, stall = lines[-2].split()
    require(int(count) == samples and int(exc0) <= steps and
            int(consumed) <= (polls if samples else 0) and
            pulse_polls <= (polls if key == "start" else 0), "impossible poll or exception count")
    active = vi > 100 and sp > 0
    require(active == (key == "control"), "unexpected activity")
    return dict(steps=steps, pc=pc, vi=vi, sp=sp, dp_sync=dp, commands_executed=int(commands),
                legacy_exc0=int(exc0), stall=stall == "true", frame_crcs=frames,
                active=active, strict=active and dp > 0 and len(frames) >= 2,
                clean=active and dp > 0 and stall == "false" and int(exc0) <= 10**6,
                checkpoint=states[0], polls=polls, supplied=samples, polls_with_sample=int(consumed),
                start_polls=pulse_polls)


def source_hash(args):
    with tempfile.TemporaryDirectory(dir=args.out.parent) as tmp:
        build = Path(tmp) / "source"
        stage(build)
        generated = build_hash(build)
    require(generated == build_hash(args.build), "instrumented source drift")
    return generated


def run(args, paths):
    args.out.mkdir(mode=0o700)

    def execute(key):
        rom, pad = paths[key]
        raw, log = (args.out / f"{key}.{ext}" for ext in ("raw", "log"))
        with log.open("xb") as stream:
            command = [args.runner, rom, raw, pad, "start" if key == "start" else "pad"]
            subprocess.run(command, stdout=stream, check=True, timeout=1200)
        require(log.read_bytes().endswith(b"DONE\n"), "runner failed")

    with ThreadPoolExecutor(max_workers=len(paths)) as workers:
        list(workers.map(execute, paths))


def provenance(args):
    return dict(mode="default", oracle="software", scope="subset", release="open",
                crates_sha256=tree_digest(ROOT / "crates"), generated_sha256=source_hash(args),
                scripts={str(p.relative_to(ROOT)): digest(p) for folder in
                         (HERE, HERE.parent / "boot_trace") for p in sorted(folder.glob("*.py"))},
                runner_sha256=digest(args.runner), manifest_sha256=MANIFEST,
                classifier_sha256=CLASSIFIER)


def playback(polls, replies):
    return polls > 0 and bool(replies["sampled"] or replies["starts"])


def report(args, paths):
    rows = {}
    for key, (_, pad) in paths.items():
        raw, log = (args.out / f"{key}.{ext}" for ext in ("raw", "log"))
        result = score(key, log.read_text().splitlines(), pad.stat().st_size // 4)
        evidence = analyze(key, raw, result, pad)
        replies = evidence["controller"]
        result["playback"] = playback(result["polls"], replies)
        slug, rom_hash, pad_hash = CASES[key]
        with raw.open("rb") as stream:
            raw_hash = hashlib.file_digest(stream, "sha256").hexdigest()
        rows[key] = dict(slug=slug, rom_sha256=rom_hash, pad_sha256=pad_hash,
                         log_sha256=digest(log), raw_sha256=raw_hash,
                         timeline=evidence, outcome=result)
    require(rows["neutral"]["timeline"]["prefix_sha256"] == rows["start"]["timeline"]["prefix_sha256"],
            "short control timelines differ")
    require(rows["start"]["outcome"]["playback"] and rows["control"]["outcome"]["playback"],
            "expected input response missing")
    return dict(**provenance(args), rows=rows)


def check_identity(record, candidate):
    require(isinstance(record, dict) and isinstance(record.get("rows"), dict)
            and set(record["rows"]) == set(CASES), "wrong case identities")
    check({k: v for k, v in record.items() if k != "rows"}, candidate)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("runner", "build", "fleet", "roms", "out"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    require(not args.out.resolve().is_relative_to(ROOT), "keep private data outside Git")
    paths = inputs(args.fleet, args.roms)
    path = args.out / "summary.json"
    identity = provenance(args)
    if args.run:
        run(args, paths)
    else:
        check_identity(json.loads(path.read_bytes(), object_pairs_hook=unique), identity)
    current = report(args, paths)
    check_identity(current, identity)
    if args.run:
        with path.open("x") as stream:
            json.dump(current, stream, sort_keys=True, indent=2)
    check(json.loads(path.read_bytes(), object_pairs_hook=unique), current)
    print("Wait and boot control verified. C1 remains open.")


if __name__ == "__main__":
    main()
