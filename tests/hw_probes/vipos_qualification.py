"""Offline warm model comparison of qualified physical-layout VI position images."""
from argparse import ArgumentParser
import json
from pathlib import Path
import re
import secrets
import sys
import tempfile

from audit_pair import digest, require
from run import LIMIT
from vipos import BAND, STUDIES, contrast, summarize
from vipos_qualification_images import PINS, build, canonical, load, manifest, pair, read
from viwidth_study import trial
from viwidth_transport import decode_log


def legs(study, runner_sha):
    require(type(runner_sha) is str and re.fullmatch(r"[a-f0-9]{64}", runner_sha), "bad runner ID")
    for mode in ("default", "pipeline"):
        for name in pair(study):
            meta = dict(profile=name, mode=mode, domain="I_boot", reset="warm", memory_bytes=8 << 20,
                        controllers="none", discovery=True, max_steps=LIMIT,
                        runner_sha256=runner_sha, rom_sha256=PINS[name][2])
            for i in range(3):
                yield f"{mode}-{name}-{i}", meta


def fresh(seen):
    while True:
        nonce = secrets.randbits(64)
        if nonce >> 32 and nonce & 0xffffffff and nonce not in seen:
            seen.add(nonce)
            return nonce


def check_order(log, pipeline, silent):
    """Require the warm session in wire order before decoding its contents."""
    lines = log.splitlines()
    tags = [line.partition(b" ")[0] for line in lines]
    expected = [b"RATTLEN64_PIPELINE"] if pipeline else []
    expected.append(b"RATTLEN64_WARM_PRIMER")
    for tag, count in ((b"N64C", 0 if silent else 66), (b"N64P", 128)):
        if count:
            size = 56 + 40 * count
            for offset in range(0, size, 32):
                i = len(expected)
                require(i < len(lines) and len(lines[i]) == 5 + 2 * min(32, size - offset),
                        "wrong discovery chunk length or order")
                expected.append(tag)
    # Native runners may print a blank separator just before the exit record.
    if lines[-2:-1] == [b""]:
        expected.append(b"")
    expected.append(b"NEMU64_DONE")
    require(tags == expected, "wrong warm session order")


def read_leg(study, path, meta, seen):
    pre = read(path / "manifest.json")
    require(type(pre) is dict, "bad pre-run manifest")
    challenge = pre.get("nonce")
    require(type(challenge) is str and re.fullmatch(r"[0-9a-f]{16}", challenge)
            and int(challenge[:8], 16) and int(challenge[8:], 16) and challenge not in seen,
            "missing or reused warm challenge")
    require(canonical(pre) == canonical(dict(**meta, nonce=challenge)), "wrong leg metadata")
    seen.add(challenge)
    log = (path / "model.log").read_bytes()
    silent = meta["profile"].endswith("-silent")
    check_order(log, meta["mode"] == "pipeline", silent)
    return decode_log(study, log, int(challenge, 16), True, silent, meta["mode"])


def reconstruct(study, out, runner_sha):
    profiles = {"default": {}, "pipeline": {}}
    seen = set()
    failed = False
    for folder, meta in legs(study, runner_sha):
        sample = read_leg(study, out / folder, meta, seen)
        failed |= bool(sample["failures"])
        panel = profiles[meta["mode"]].setdefault(meta["profile"], dict(**meta, samples=[], contrasts=[]))
        panel["samples"].append(sample)
    for panel in profiles["pipeline"].values():
        panel["contrasts"] = contrast(study, panel["samples"])
    outcome = summarize(study, profiles)
    return dict(profiles=profiles, unique_nonces=len(seen), band=BAND,
                outcome="invalid controls" if failed else outcome, unresolved_hardware_cells=4)


def verify(study, out, runner_sha):
    expected = reconstruct(study, out, runner_sha)
    require(canonical(read(out / "summary.json")) == canonical(expected), "changed position result")
    return expected


def model(study, bundle, runner):
    images = load(study, bundle)
    runner = runner.resolve(strict=True)
    runner_sha = digest(runner.read_bytes())
    out = Path(tempfile.mkdtemp(prefix=study.group+"-warm-"))
    print(f"Evidence directory {out}", file=sys.stderr, flush=True)
    used = set()
    for folder, meta in legs(study, runner_sha):
        require(digest(runner.read_bytes()) == runner_sha, "runner changed")
        trial(study, images[meta["profile"]], runner, meta, fresh(used), out / folder)
    result = reconstruct(study, out, runner_sha)
    (out / "summary.json").write_bytes(canonical(result) + b"\n")
    return verify(study, out, runner_sha)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("span", choices=STUDIES)
    sub = parser.add_subparsers(dest="action", required=True)
    command = sub.add_parser("build")
    command.add_argument("reference", type=Path)
    command.add_argument("license", type=Path)
    command.add_argument("bundle", type=Path)
    sub.add_parser("verify-bundle").add_argument("bundle", type=Path)
    command = sub.add_parser("model")
    command.add_argument("runner", type=Path)
    command.add_argument("bundle", type=Path)
    command.add_argument("--warm", action="store_true", required=True)
    command.add_argument("--repeat", type=int, choices=[3], required=True)
    command = sub.add_parser("verify")
    command.add_argument("runner", type=Path)
    command.add_argument("directory", type=Path)
    args = parser.parse_args()
    study = STUDIES[args.span]
    if args.action == "build":
        result = build(study, args.reference, args.license, args.bundle)
    elif args.action == "verify-bundle":
        load(study, args.bundle)
        result = manifest(study)
    elif args.action == "model":
        result = model(study, args.bundle, args.runner)
    else:
        result = verify(study, args.directory, digest(args.runner.read_bytes()))
    print(json.dumps(result, indent=2))
    raise SystemExit(int(result.get("outcome") == "invalid controls"))


if __name__ == "__main__":
    main()
