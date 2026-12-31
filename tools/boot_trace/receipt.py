"""Run or recheck the C1 pair locally. Raw traces and ROMs must stay outside Git."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from boot_records import divergence, require, summarize
from prepare import HERE, ROOT, prepare

sys.path.insert(0, str(ROOT / "tools/verify_cleanroom"))
from replay_core import tree_digest

MANIFEST = "9559f8270830163f9c3d959243a912a0384d58cab621ef4b2f63e1d1f7669fe2"
CLASSIFIER = "421740032f5ac2a12a2e56125f536a4b9c1b4536c07c4aa6c04d163429f4cb6f"
CASES = {
    "dk": ("donkey_kong_64", "b6347d9f1f75d38a88d829b4f80b1acf0d93344170a5fbe9546c484dae416ce3",
           "289046854f50caafbef61d56481934e708900e47b6395cc11bcd5d4f8b5083c7"),
    "bt": ("banjo_tooie_usa", "9ec37fba6890362eba86fb855697a9cff1519275531b172083a1a6a045483583",
           sha256(b"").hexdigest()),
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def build_hash(root):
    h = sha256()
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if "target" not in rel.parts and (path.suffix in {".rt", ".antt"} or
                                          path.name in {"Rattle.json", "maraca.toml"}):
            h.update(rel.as_posix().encode() + b"\0" + bytes.fromhex(digest(path)))
    return h.hexdigest()


def inputs(fleet, roms):
    manifest = fleet / "results_317.json"
    require(digest(manifest) == MANIFEST and digest(fleet / "run_fleet.py") == CLASSIFIER,
            "C1 manifest or classifier drift")
    rows = json.loads(manifest.read_bytes())["games"]
    games = {r["slug"]: r for r in rows}
    require(len(games) == len(rows) == 317, "missing or repeated game")
    paths = {}
    for key, (slug, rom_hash, pad_hash) in CASES.items():
        row = games[slug]
        rom = roms / row["filename"]
        pad = (fleet.parent / "tas_full_library/inputs" / (slug + ".pad")
               if row["source"] == "tas" else fleet / "empty.pad")
        require(row["cic"] == "CIC-6105" and digest(rom) == rom_hash and
                digest(pad) == pad_hash, f"{slug} identity mismatch")
        paths[key] = (rom, pad)
    return paths


def run_pair(args, paths):
    out = args.out
    out.mkdir(mode=0o700)
    for full in (False, True):
        for key, (rom, pad) in paths.items():
            raw = out / (key + (".raw" if full else ".short"))
            log = out / (key + (".log" if full else ".short.log"))
            command = [args.runner, rom, raw] + (["--full", pad] if full else [])
            with log.open("xb") as stream:
                subprocess.run(command, stdout=stream, check=True, timeout=1200)
            require(log.read_bytes().endswith(b"DONE\n"), "runner failed")


def validate_log(lines, full):
    number, word = r"(?:0|[1-9][0-9]*)", r"[0-9A-F]{8}"
    state = rf"STATE {number} {word}(?: {number}){{5}} {word}"
    require(len(lines) >= 13 + full and lines[0] == "BOOT 8388608 1 145 1"
            and lines[-1] == "DONE", "wrong setup or truncated run")
    require(re.fullmatch(rf"COUNTS(?: {number}){{3}} (?:true|false)", lines[-2]),
            "invalid counts")
    if not full:
        require(lines[-2].startswith("COUNTS 0 0 "), "nonneutral control")
    tail = [line for line in lines if line.startswith("TAIL ")]
    require(len(tail) == 9 and all(re.fullmatch(rf"TAIL {step} {word}", line)
            for step, line in enumerate(tail, 19_999_992)), "invalid control tail")
    for line in lines[1:-2]:
        require(re.fullmatch(state, line) or re.fullmatch(
            rf"(?:FRAME|LAST) {number} {number} (?:{word}|NONE)", line)
                or line.startswith("TAIL "), "invalid telemetry")
    require(sum(line.startswith("STATE ") for line in lines) == 1 + full and
            lines[-3].startswith("STATE "), "wrong state count")


def frame_crcs(lines, states):
    # One sample for every 60th VI, including explicit blank frames.
    frames = set()
    last_step = last_vi = 0
    checkpoint, final = states
    short_vi, final_vi = int(checkpoint[3]), int(final[3])
    boundary = 0
    for line in lines[1:-4]:
        if line.startswith(("TAIL ", "STATE ")):
            boundary = int(line.split()[1])
            require(last_step <= boundary, "frame after checkpoint")
        if line.startswith("FRAME "):
            _, step, vi, crc = line.split()
            step, vi = int(step), int(vi)
            require(vi == last_vi + 60 and step >= last_step + 60 and vi <= final_vi,
                    "invalid frame cadence")
            require(step > boundary and (step <= 20_000_000) == (vi <= short_vi)
                    and abs(step - 20_000_000) >= abs(vi - short_vi), "frame outside control window")
            last_step, last_vi = step, vi
            if crc != "NONE":
                frames.add(crc)
    tag, step, vi, crc = lines[-4].split()
    require(tag == "LAST" and (step, vi) == (final[1], final[3]) and
            int(step) >= last_step + final_vi - last_vi and final_vi - last_vi < 60,
            "missing or mistimed final frame")
    if last_step == int(step):
        require(lines[-5] == "FRAME " + lines[-4][5:], "conflicting final frame")
    if crc != "NONE":
        frames.add(crc)
    return sorted(frames)


def outcome(short, full, samples):
    validate_log(short, False)
    validate_log(full, True)
    require(short[:-2] == full[:len(short)-2], "20M control differs")
    states = [line.split() for line in full if line.startswith("STATE ")]
    require(states[0][1] == "20000000", "missing 20M state")
    require(sum(line.startswith("LAST ") for line in full) == 1 and
            not any(line.startswith("LAST ") for line in short), "unexpected last frame")
    _, cycles, pc, vi, sp, dp, commands, polls, cookie = states[-1]
    cycles, vi, sp, dp, polls = map(int, (cycles, vi, sp, dp, polls))
    require(cycles >= 20_000_000 + vi - int(states[0][3]) and
            ((cycles == 10**9 and vi <= 10000) or (cycles <= 10**9 and vi == 10000)),
            "wrong horizon")
    _, count, consumed, exc0, stall = full[-2].split()
    short_exc, short_stall = short[-2].split()[-2:]
    require(int(count) == samples and int(consumed) <= (polls if samples else 0)
            and int(short_exc) <= min(20_000_000, int(exc0)) and int(exc0) <= cycles
            and (short_stall == "false" or stall == "true"), "bad counts")
    require(all(int(states[0][i]) <= int(states[1][i]) for i in range(3, 8)),
            "decreasing counter")
    frames = frame_crcs(full, states)
    # The archived C1 runner called dp_sync_count "rdp_cmds".
    # Preserve that classifier independently of the true command count.
    active = vi > 100 and sp > 0
    return dict(steps=cycles, pc=pc, vi=vi, sp=sp, dp_sync=dp, polls=polls,
                rdp_cmds=dp, commands_executed=int(commands),
                cookie=cookie, supplied=samples, polls_with_input=int(consumed),
                legacy_exc0=int(exc0), stall=stall == "true", frame_crcs=frames,
                active=active, strict=active and dp > 0 and len(frames) >= 2,
                clean=active and dp > 0 and stall == "false" and int(exc0) <= 10**6)


def source_hash(args):
    with tempfile.TemporaryDirectory(dir=args.out.parent) as tmp:
        build = Path(tmp) / "source"
        prepare(build)
        generated = build_hash(build)
    require(generated == build_hash(args.build), "instrumented source drift")
    return generated


def report(args, paths):
    generated = source_hash(args)
    rows, traces = {}, []
    for key, (_, pad) in paths.items():
        slug, rom_hash, pad_hash = CASES[key]
        raw, short, log, control = (args.out / (key + ext) for ext in
                                    (".raw", ".short", ".log", ".short.log"))
        data = raw.read_bytes()
        require(sha256(data).hexdigest() == digest(short), "raw control differs")
        traces.append(data)
        stats = outcome(control.read_text().splitlines(), log.read_text().splitlines(),
                        pad.stat().st_size // 4)
        rows[slug] = dict(rom_sha256=rom_hash, pad_sha256=pad_hash,
                          raw_sha256=digest(raw), short_log_sha256=digest(control),
                          full_log_sha256=digest(log), trace=summarize(data), outcome=stats)
    return dict(mode="default", oracle="software", scope="subset", release="open",
                crates_sha256=tree_digest(ROOT / "crates"), generated_sha256=generated,
                scripts={p.name: digest(p) for p in sorted(HERE.glob("*.py"))},
                runner_sha256=digest(args.runner), manifest_sha256=MANIFEST,
                classifier_sha256=CLASSIFIER, rows=rows, first_difference=divergence(*traces))


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), "duplicate receipt field")
    return dict(pairs)


def check(expected, actual):
    require(json.dumps(expected, sort_keys=True) == json.dumps(actual, sort_keys=True),
            "missing or mismatched receipt")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("runner", "build", "fleet", "roms", "out"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--run", action="store_true", help="create a new private output directory")
    args = parser.parse_args()
    require(not args.out.resolve().is_relative_to(ROOT), "use scratch outside Git")
    paths = inputs(args.fleet, args.roms)
    if args.run:
        source_hash(args)
        run_pair(args, paths)
    current = report(args, paths)
    path = args.out / "summary.json"
    if args.run:
        with path.open("x") as stream:
            json.dump(current, stream, sort_keys=True, indent=2)
    check(json.loads(path.read_bytes(), object_pairs_hook=unique), current)
    print("Trace pair verified. C1 remains open.")


if __name__ == "__main__":
    main()
