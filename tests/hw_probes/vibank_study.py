"""Package and score the standalone VI origin experiment, with no device I/O."""
from argparse import ArgumentParser
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

import audit_pair
import check_vibank
import physical
import run
from vibank import EARLY, MID, contrast, decode_words


@contextmanager
def registered(study=EARLY):
    """Install only this discovery schema for the duration of the offline adapter."""
    group_name, keys = study.group, study.keys
    checker = check_vibank.MID if study == MID else check_vibank
    option = " --mid" if study == MID else ""
    old_cases, platform = physical.cases, run.PLATFORM
    if group_name in run.GROUPS or group_name in physical.CHECKS or set(keys) & run.EXPECTED.keys():
        raise ValueError("VI study registration collision")

    def cases(group, discovery=False):
        if group != group_name:
            return old_cases(group, discovery)
        if not discovery:
            raise ValueError("VI measurements require discovery")
        rows = old_cases(group, discovery)
        for row in rows:
            row.update(expected_spec="measurement only", detail_field="reserved (zero)",
                       replay_cmd=f'python3 -B tests/hw_probes/vibank_study.py{option} model "$RUNNER" "$BUNDLE" --warm')
        return rows

    try:
        run.GROUPS[group_name] = study.layout
        run.EXPECTED.update(dict.fromkeys(keys, 0))
        run.CHECKPOINTS[group_name] = (64,)
        run.PLATFORM = (*platform, group_name)
        physical.CHECKS[group_name] = checker
        physical.cases = cases
        yield
    finally:
        physical.cases, run.PLATFORM = old_cases, platform
        del run.GROUPS[group_name], run.CHECKPOINTS[group_name], physical.CHECKS[group_name]
        for key in keys:
            del run.EXPECTED[key]


def decode_log(log, nonce, warm, silent, pipeline, study=EARLY):
    """Use the standard N64P integrity and checkpoint validators on discovery data."""
    lines = log.splitlines()
    if log.startswith(b"RATTLEN64_PIPELINE enabled\n") != pipeline:
        raise ValueError("timing mode mismatch")
    # The legacy framing path checks nonce, sequence, CRC, reset and exit
    # without comparing measured auxiliary words to a prescribed timing.
    platform = run.PLATFORM
    try:
        run.PLATFORM = tuple(p for p in platform if p != study.group)
        steps, rows = run.decode(study.group, nonce, log, warm)
    finally:
        run.PLATFORM = platform
    parts = [i for i, line in enumerate(lines) if line.startswith(b"N64P ")]
    blob = bytes.fromhex(b"".join(lines[i][5:] for i in parts).decode())
    strict = run.decode_block(study.group, nonce, blob, int(warm), discovery=True)
    if rows != strict:
        raise ValueError("VI discovery rows disagree")
    run.check_prefixes(study.group, lines, parts[0], blob, silent)
    mode = "pipeline" if pipeline else "default"
    return dict(steps=steps, **decode_words([r[6] for r in rows], mode, study))


def trial(runner, bundle, name, mode, warm, nonce, out, study):
    rom = (bundle / (name + ".z64")).read_bytes()
    if len(rom) != 0x101000 or rom[:4] != bytes.fromhex("80371240"):
        raise ValueError("wrong VI image")
    if (bundle / "bundle_manifest.json").exists():
        info = audit_pair.read(bundle / "bundle_manifest.json")
        if info["discovery"] is not True:
            raise ValueError("wrong VI bundle mode")
        audit_pair.validate_rom(rom, info["profiles"][name], study.group)
    else:
        if warm:
            raise ValueError("warm replay requires a physical discovery bundle")
        physical.CHECKS[study.group].check_image((bundle / (name + ".dis")).read_text(), rom)
    out.mkdir()
    meta = dict(profile=name, mode=mode, nonce=f"{nonce:016x}", domain="I_boot",
                reset="warm" if warm else "cold", memory_bytes=8 << 20, controllers="none",
                discovery=True, max_steps=run.LIMIT, runner_sha256=sha256(runner.read_bytes()).hexdigest(),
                rom_sha256=sha256(rom).hexdigest())
    (out / "manifest.json").write_text(json.dumps(meta, indent=2) + "\n")
    pipeline = mode == "pipeline"
    with tempfile.TemporaryDirectory() as tmp:
        boot = Path(tmp) / "boot.z64"
        with boot.open("wb") as fp:
            fp.write(rom)
            fp.seek(0x03f00fc0)
            fp.write(nonce.to_bytes(8, "big"))
        cmd = [runner, boot, str(run.LIMIT)] + (["--pipeline"] if pipeline else [])
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, timeout=120)
        (out / "model.log").write_bytes(proc.stdout)
        proc.check_returncode()
    return decode_log(proc.stdout, nonce, warm, name.endswith("-silent"), pipeline, study), meta


def model(args, study=EARLY):
    out = Path(tempfile.mkdtemp(prefix="vibank-"))
    print(f"Evidence directory {out}", file=sys.stderr, flush=True)
    used = {0}
    result = {}
    for mode in ("default", "pipeline"):
        result[mode] = {}
        for name in (study.group, study.group + "-silent"):
            samples = []
            for index in range(args.repeat):
                nonce = secrets.randbits(64)
                while nonce in used:
                    nonce = secrets.randbits(64)
                used.add(nonce)
                sample, meta = trial(args.runner.resolve(), args.bundle, name, mode, args.warm, nonce,
                                     out / f"{mode}-{name}-{index}", study)
                samples.append(sample)
            del meta["nonce"]
            result[mode][name] = dict(**meta, samples=samples,
                                      contrasts=contrast(samples, study) if mode == "pipeline" else [])
    report = dict(profiles=result, unique_nonces=len(used)-1)
    (out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    return report, any(s["failures"] for mode in result.values()
                       for profile in mode.values() for s in profile["samples"])


def hardware(args, study=EARLY):
    keys = study.keys
    audit = audit_pair.audit(args.bundle, study.group, args.reset, args.captures, set(), diagnose=True)
    if audit["discovery"] is not True:
        raise ValueError("missing VI discovery mode")
    raw = audit["runs"] if audit.get("drift") else [audit] * 6
    samples = []
    for sample in raw:
        values = dict.fromkeys(keys, 0)
        for change in sample["differences"]:
            key = change["id"], change["index"]
            if values[key] != 0 or change["model"] != 0:
                raise ValueError("inconsistent measurement")
            values[key] = change["hardware"]
        row = decode_words(list(values.values()), "hardware", study)
        if sample["records"] != len(keys) or row["digest"] != sample["digest"]:
            raise ValueError("incorrect VI digest")
        samples.append(row)
    identity = audit_pair.read(args.captures[0] / "manifest.json")
    result = dict(group=study.group, domain="I_boot", memory_bytes=8 << 20, controllers="none",
                  reset=args.reset, frames=audit["frames"], rom_sha256=audit["hashes"],
                  capture_commit=identity["commit"], capture_diff=identity["diff_sha256"],
                  varying=audit.get("varying", []), samples=samples,
                  normal=contrast(samples[:3], study), silent=contrast(samples[3:], study))
    return result, bool(result["varying"] or any(s["failures"] for s in samples))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--mid", action="store_true", help="use the mid-frame offset holdout")
    sub = parser.add_subparsers(dest="action", required=True)
    build = sub.add_parser("build")
    build.add_argument("reference", type=Path)
    build.add_argument("license", type=Path)
    build.add_argument("bundle", type=Path)
    replay = sub.add_parser("model")
    replay.add_argument("runner", type=Path)
    replay.add_argument("bundle", type=Path)
    replay.add_argument("--warm", action="store_true")
    replay.add_argument("--repeat", type=int, default=1, choices=range(1, 11))
    capture = sub.add_parser("audit")
    capture.add_argument("bundle", type=Path)
    capture.add_argument("reset", choices=["warm", "cold"])
    capture.add_argument("captures", type=Path, nargs=6)
    args = parser.parse_args()
    study = MID if args.mid else EARLY
    with registered(study):
        if args.action == "build":
            physical.build_pair(study.group, args.reference.resolve(), args.license, args.bundle.resolve(), True)
            return
        report, failed = model(args, study) if args.action == "model" else hardware(args, study)
    print(json.dumps(report, indent=2))
    raise SystemExit(int(failed))


if __name__ == "__main__":
    main()
