"""Build, replay, and audit the CPU/COP1 VI field-window discovery pair."""
import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import secrets
import tempfile

import audit_pair
from cop1_vi import registered
import physical
import run

GROUP = "next_vi_field_timing"
START = 0x800006A0
END = 0x80000850
DIGEST = "9044061dd1163752c5993008d3d397451b6b7f4c04e3fb082703e9fa82a8f59b"
IDS = (5570, 5571)
MAGIC = 0x56465431
OPERATIONS = ("addu", "abs.d", "div.s/zero")
ARMS = ("scanout", "blank")
ARM_WORDS = 2 * len(OPERATIONS) * 2
WORDS = len(ARMS) * ARM_WORDS


class Checker:
    def load(self, rom, entry_offset):
        offset = entry_offset + START - 0x80000400
        self.KERNEL = rom[offset:offset + END - START]
        if sha256(self.KERNEL).hexdigest() != DIGEST:
            raise ValueError("VI field timing machine words changed")

    def check_image(self, disassembly, rom):
        for address, suffix in ((START, ""), (END, "_end")):
            if disassembly.count(f"{address:08x} <probe_vi_field_timing{suffix}>:") != 1:
                raise ValueError("VI field timing kernel moved")
        self.load(rom, 0x1000)
        return START


@contextmanager
def profile(geometry=False):
    flag = "--geometry " if geometry else ""
    expected = {(IDS[0], 0): MAGIC, **{(IDS[1], i): 0 for i in range(WORDS)}}
    with registered(GROUP, expected, WORDS, Checker(), IDS,
                    f'python3 -B tests/hw_probes/vi_field_timing.py {flag}replay "$RUNNER" "$BUNDLE" --warm') as checker:
        yield checker


def describe(words):
    if len(words) != WORDS + 1 or words[0] != MAGIC:
        raise ValueError("incomplete VI field timing sample")
    report = {}
    for index, arm in enumerate(ARMS):
        offset = 1 + index * ARM_WORDS
        arm_words = words[offset:offset + ARM_WORDS]
        if index and not any(arm_words):
            report[arm] = None
            continue
        if any(word <= 0 for word in arm_words):
            raise ValueError(f"incomplete VI field timing arm {arm}")
        samples = iter(zip(arm_words[::2], arm_words[1::2], strict=True))
        report[arm] = []
        for _ in range(2):
            operations = {}
            for operation in OPERATIONS:
                iterations, count = next(samples)
                operations[operation] = {"iterations": iterations, "count": count}
            report[arm].append(operations)
    return report


def replay(runner, images, warm, checker):
    capture_dir = Path(tempfile.mkdtemp(prefix="rn64-vi-field-replay-"))
    result = {"evidence": str(capture_dir), "reset": "warm" if warm else "cold"}
    manifest_path = images / "bundle_manifest.json"
    manifest = audit_pair.read(manifest_path) if manifest_path.is_file() else None
    if warm and manifest is None:
        raise ValueError("warm replay requires the physical discovery bundle")
    for pipeline, mode in ((False, "default"), (True, "pipeline")):
        results = result[mode] = {}
        out = capture_dir / mode
        out.mkdir()
        for suffix in ("", "-silent"):
            name = GROUP + suffix
            image = images / (name + ".z64")
            rom = image.read_bytes()
            if manifest is None:
                checker.check_image(image.with_suffix(".dis").read_text(), rom)
            else:
                checker.load(rom, 0x1960)
                audit_pair.validate_rom(rom, manifest["profiles"][name], GROUP)
            rows = run.run(runner.resolve(), GROUP, suffix, out, secrets.randbits(64) or 1,
                           pipeline, images, warm=warm, discovery=True)
            results[name] = describe([row[6] for row in rows])
    return result


def qualify(bundle, capture, silent, checker):
    """Check that a single console pilot measured every configured arm."""
    name = GROUP + ("-silent" if silent else "")
    info = audit_pair.read(bundle / "bundle_manifest.json")
    if info.get("discovery") is not True:
        raise ValueError("VI pilot requires a discovery bundle")
    rom = (bundle / (name + ".z64")).read_bytes()
    checker.load(rom, 0x1960)
    profile_info = info["profiles"][name]
    audit_pair.validate_rom(rom, profile_info, GROUP)
    rows, frame, source = audit_pair.check_one(capture, name, rom, "warm", set(), discovery=True)
    measurements = describe([row[6] for row in rows])
    skipped = [arm for arm, sample in measurements.items() if sample is None]
    return {
        "profile": name,
        "reset": "warm",
        "rom_sha256": profile_info["rom_sha256"],
        "capture_manifest_sha256": sha256((capture / "manifest.json").read_bytes()).hexdigest(),
        "capture_source_commit": source[0],
        "capture_source_diff_sha256": source[1],
        "frame": frame,
        "status": "blocked" if skipped else "ready",
        "skipped_arms": skipped,
        "measurements": measurements,
    }


def audit(bundle, captures, checker):
    checker.load((bundle / (GROUP + ".z64")).read_bytes(), 0x1960)
    result = audit_pair.audit(bundle, GROUP, "warm", captures, set(), diagnose=True)
    result["measurements"] = []
    for sample in result["runs"] if result.get("drift") else [result]:
        words = [0] * (WORDS + 1)
        words[0] = MAGIC
        for row in sample["differences"]:
            if row["id"] != IDS[1] or not 0 <= row["index"] < WORDS:
                raise ValueError("unexpected VI field timing record")
            words[row["index"] + 1] = row["hardware"]
        result["measurements"].append(describe(words))
    return result


def main():
    global GROUP, MAGIC, ARMS, WORDS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--geometry", action="store_true")
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build")
    for key in ("reference", "license", "bundle"):
        build.add_argument(key, type=Path)
    replay_command = commands.add_parser("replay")
    replay_command.add_argument("runner", type=Path)
    replay_command.add_argument("bundle", type=Path)
    replay_command.add_argument("--warm", action="store_true")
    qualify_command = commands.add_parser("qualify", help="check one warm console pilot before repeats")
    qualify_command.add_argument("bundle", type=Path)
    qualify_command.add_argument("capture", type=Path)
    qualify_command.add_argument("--silent", action="store_true", help="expect the silent observer ROM")
    audit_command = commands.add_parser("audit")
    audit_command.add_argument("bundle", type=Path)
    audit_command.add_argument("captures", nargs=6, type=Path)
    args = parser.parse_args()
    if args.geometry:
        GROUP += "_geometry"
        MAGIC = 0x56465432
        ARMS = ("scanout", "empty_v_video", "h_sync_3101")
        WORDS = len(ARMS) * ARM_WORDS
    with profile(args.geometry) as checker:
        if args.command == "build":
            physical.build_pair(GROUP, args.reference.resolve(), args.license.resolve(),
                                args.bundle.resolve(), discovery=True)
            return
        if args.command == "replay":
            result = replay(args.runner, args.bundle, args.warm, checker)
        elif args.command == "qualify":
            try:
                result = qualify(args.bundle, args.capture, args.silent, checker)
            except (OSError, KeyError, ValueError) as error:
                parser.exit(2, f"VI pilot qualification failed: {error}\n")
        else:
            result = audit(args.bundle, args.captures, checker)
        print(json.dumps(result, indent=2))
        if args.command == "qualify":
            return int(result["status"] != "ready")


if __name__ == "__main__":
    raise SystemExit(main())
