"""Build and read the standalone COP1/VI timing contrast without device I/O."""
import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import secrets
import tempfile

import audit_pair
import physical
import run

BASE = 0x800006A0
OPERATIONS = ("nop", "abs.s", "add.s", "mul.s", "mul.s/power-of-two", "div.s", "sqrt.s", "cvt.w.s")
EARLY_OUT = ("mul.s/zero", "div.s/zero", "sqrt.s/zero")
MAGIC = 0x43563130


class Checker:
    def __init__(self, extended):
        self.name = "cop1_vi_extended" if extended else "cop1_vi"
        self.end = 0x80000E50 if extended else 0x80000C50
        self.digest = ("94130dd8472d26c7b6015d7b2cbace955ec93d87344b56154172d175d077a514" if extended
                       else "661eee1fde31e179b91a2e225232ee21b55b6965f0a7fda1723a25c82b077dbb")

    def load(self, rom, entry_offset):
        offset = entry_offset + BASE - 0x80000400
        self.KERNEL = rom[offset:offset + self.end - BASE]
        if sha256(self.KERNEL).hexdigest() != self.digest:
            raise ValueError("COP1/VI machine words changed")

    def check_image(self, disassembly, rom):
        if any(disassembly.count(f"{address:08x} <{name}>:") != 1 for address, name in
               ((BASE, f"probe_{self.name}"), (self.end, f"probe_{self.name}_end"))):
            raise ValueError("COP1/VI kernel moved")
        self.load(rom, 0x1000)
        return BASE


@contextmanager
def registered(group, expected, count, checker, ids=(5560, 5561), replay_cmd=None):
    if (group in run.GROUPS or group in run.CHECKPOINTS or group in physical.CHECKS
            or expected.keys() & run.EXPECTED.keys()):
        raise ValueError("COP1/VI profile collision")
    platform, cases, decode = run.PLATFORM, physical.cases, run.decode

    def discovery_cases(name, discovery=False):
        rows = cases(name, discovery)
        if name == group:
            flag = " --extended" if group.endswith("_extended") else ""
            for row in rows:
                row["replay_cmd"] = replay_cmd or f'python3 -B tests/hw_probes/cop1_vi.py{flag} replay "$RUNNER" "$BUNDLE"'
        return rows

    def measured(name, nonce, log, warm=False, silent=None, discovery=False, fixture=None):
        if name == group:
            return run._decode_session(name, nonce, log, warm, silent, discovery)
        return decode(name, nonce, log, warm, silent, discovery, fixture)

    try:
        run.GROUPS[group] = (*ids, [1, count])
        run.CHECKPOINTS[group] = ()
        run.EXPECTED.update(expected)
        run.PLATFORM = (*platform, group)
        physical.CHECKS[group] = checker
        physical.cases = discovery_cases
        run.decode = measured
        yield checker
    finally:
        run.PLATFORM, physical.cases, run.decode = platform, cases, decode
        del run.GROUPS[group], run.CHECKPOINTS[group], physical.CHECKS[group]
        for key in expected:
            del run.EXPECTED[key]


def describe(words, operations):
    if words[0] != MAGIC or any(not 0 < word < 65536 for word in words[1:]):
        raise ValueError("invalid COP1/VI measurements")
    return {name: {"control_count": a, "vi_count": b, "vi_delta": b - a} for name, a, b in
            zip(operations, words[1::2], words[2::2], strict=True)}


def summarize_controlled_capture(result, operations):
    samples = result["runs"] if result.get("drift") else [result]
    reports = []
    for sample in samples:
        words = [0] * (2 * len(operations))
        for item in sample["differences"]:
            if item["id"] != 5561 or not 0 <= item["index"] < len(words):
                raise ValueError("wrong COP1/VI magic or timing record")
            words[item["index"]] = item["hardware"]
        reports.append(describe([MAGIC, *words], operations))
    return reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extended", action="store_true", help="include fixture-shaped zero operands")
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build")
    for key in ("reference", "license", "bundle"):
        build.add_argument(key, type=Path)
    replay = commands.add_parser("replay")
    replay.add_argument("runner", type=Path)
    replay.add_argument("bundle", type=Path)
    replay.add_argument("--warm", action="store_true", help="require the experimental primer runner")
    audit = commands.add_parser("audit")
    audit.add_argument("bundle", type=Path)
    audit.add_argument("captures", nargs=6, type=Path)
    args = parser.parse_args()
    checker = Checker(args.extended)
    group = "next_" + checker.name
    operations = OPERATIONS + EARLY_OUT if args.extended else OPERATIONS
    count = 2 * len(operations)
    expected = {(5560, 0): MAGIC, **{(5561, i): 0 for i in range(count)}}
    with registered(group, expected, count, checker):
        if args.command == "build":
            physical.build_pair(group, args.reference.resolve(), args.license.resolve(),
                                args.bundle.resolve(), discovery=True)
            return

        manifest_path = args.bundle / "bundle_manifest.json"
        packed = manifest_path.is_file()
        manifest = audit_pair.read(manifest_path) if packed else None
        if packed and manifest.get("discovery") is not True:
            raise ValueError("expected discovery bundle")
        checker.load((args.bundle / (group + ".z64")).read_bytes(), 0x1960 if packed else 0x1000)

        if args.command == "audit":
            if not packed:
                raise ValueError("hardware audit requires physical bundle")
            result = audit_pair.audit(args.bundle, group, "warm", args.captures, set(), diagnose=True)
            result["measurements"] = summarize_controlled_capture(result, operations)
        else:
            if args.warm and not packed:
                raise ValueError("warm model requires the physical discovery bundle")
            folder = Path(tempfile.mkdtemp(prefix="rn64-cop1-vi-replay-"))
            result = {"evidence": str(folder), "reset": "warm" if args.warm else "cold",
                      "default": {}, "pipeline": {}}
            for pipeline in (False, True):
                mode = "pipeline" if pipeline else "default"
                (folder / mode).mkdir()
                for suffix in ("", "-silent"):
                    name = group + suffix
                    image = args.bundle / (name + ".z64")
                    if packed:
                        audit_pair.validate_rom(image.read_bytes(), manifest["profiles"][name], group)
                    else:
                        checker.check_image(image.with_suffix(".dis").read_text(), image.read_bytes())
                    rows = run.run(args.runner.resolve(), group, suffix, folder / mode,
                                   secrets.randbits(64) or 1, pipeline, args.bundle, warm=args.warm, discovery=True)
                    result[mode][name] = describe([row[6] for row in rows], operations)
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
