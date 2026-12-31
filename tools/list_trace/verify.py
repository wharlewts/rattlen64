"""Replay or recheck the fixed C1 timer-list subset. Use private scratch storage."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

from cases import HERE, CASES, CLASSIFIER, MANIFEST, inputs, run
from instrument import instrument
from receipt import ROOT, build_hash, check, digest, frame_crcs, require, tree_digest, unique
from witness import analyze, snapshots


def provenance(runner, build, parent):
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        staged = Path(tmp) / "staged"
        instrument(staged)
        generated = build_hash(staged)
    require(generated == build_hash(build), "generated source drift")
    files = [path for folder in (HERE, HERE.parent / "boot_trace", HERE.parent / "wait_trace")
             for path in sorted(folder.glob("*.py"))]
    files.extend([HERE / "reference.json", HERE / "record.rt", HERE.parent / "wait_trace/trace.rt"])
    return dict(mode="default", scope="subset", oracle="software", release="open",
                generated_sha256=generated, crates_sha256=tree_digest(ROOT / "crates"),
                scripts={str(p.relative_to(ROOT)): digest(p) for p in files},
                runner_sha256=digest(runner), manifest_sha256=MANIFEST, classifier_sha256=CLASSIFIER)


def score(key, lines, samples):
    # Parse only after matching the complete log against the frozen byte digest.
    require(lines[0] == "BOOT 8388608 1 63 1" and lines[-1] == "DONE", "setup or completion")
    states = [line.split() for line in lines if line.startswith("STATE ")]
    _, horizon, pc, vi, sp, dp, commands, polls, _ = states[-1]
    _, supplied, consumed, exc0, stall = lines[-2].split()
    vi, sp, dp = map(int, (vi, sp, dp))
    require(states[0][1] == "20000000" and horizon == "1000000000" and vi < 10000
            and int(supplied) == samples, "wrong checkpoint, horizon or pad count")
    frames = frame_crcs(lines, states)
    active = vi > 100 and sp > 0
    require(active == (key == "control"), "unexpected boot result")
    return dict(steps=int(horizon), pc=pc, vi=vi, sp=sp, dp_sync=dp, commands_executed=int(commands),
                polls=int(polls), samples=samples, polls_with_input=int(consumed), stall=stall == "true",
                legacy_exc0=int(exc0), checkpoint=states[0], frame_crcs=frames, active=active,
                strict=active and dp > 0 and len(frames) >= 2,
                clean=active and dp > 0 and stall == "false" and int(exc0) <= 10**6)


def results(paths, out):
    expected = json.loads((HERE / "reference.json").read_bytes(), object_pairs_hook=unique)
    hashes, rows = {}, {}
    for key, (rom, pad) in paths.items():
        log, raw = (out / f"{key}.{ext}" for ext in ("log", "raw"))
        lines = log.read_text().splitlines()
        tlb = snapshots(key, lines)
        for path in (log, raw):
            with path.open("rb") as stream:
                hashes[path.name] = hashlib.file_digest(stream, "sha256").hexdigest()
            require(expected[path.name] == hashes[path.name], f"{path.name} changed, inspect before scoring")
        outcome = score(key, lines, pad.stat().st_size // 4)
        evidence = analyze(key, raw, rom, outcome["checkpoint"])
        slug, rom_hash, pad_hash = CASES[key]
        rows[key] = dict(slug=slug, rom_sha256=rom_hash, pad_sha256=pad_hash, snapshots=tlb,
                         outcome=outcome, producer=evidence)
    check(expected, hashes)
    return dict(rows=rows, hashes=hashes)


def identity(record, current):
    require(isinstance(record, dict) and isinstance(record.get("rows"), dict)
            and set(record["rows"]) == set(CASES), "wrong subset")
    check(record.get("provenance"), current)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("runner", "build", "fleet", "roms", "out"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    args.runner = args.runner.resolve(strict=True)
    require(not args.out.resolve().is_relative_to(ROOT), "keep private logs outside Git")
    paths = inputs(args.fleet, args.roms)
    summary = args.out / "summary.json"
    before = provenance(args.runner, args.build, args.out.parent)
    if args.run:
        run(args.runner, args.out, paths)
    else:
        identity(json.loads(summary.read_bytes(), object_pairs_hook=unique), before)
    current = dict(provenance=before, **results(paths, args.out))
    identity(current, provenance(args.runner, args.build, args.out.parent))
    check(list(paths), list(inputs(args.fleet, args.roms)))
    if args.run:
        with summary.open("x") as stream:
            json.dump(current, stream, sort_keys=True, indent=2)
    check(json.loads(summary.read_bytes(), object_pairs_hook=unique), current)
    print("Both timer faults and controls verified. C1 remains open.")


if __name__ == "__main__":
    main()
