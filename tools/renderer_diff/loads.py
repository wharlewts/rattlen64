"""Replay synthetic texture transfers against dual-renderer TMEM digests."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from seeded import ANGRYLION_REVISION, HERE, REVISION, SYNC, run


def replay(runner):
    manifest = json.loads((HERE / "upstream-loads.json").read_text())
    if (manifest["revision"], manifest["angrylion_revision"]) != (REVISION, ANGRYLION_REVISION):
        raise ValueError("unexpected capture revision")
    suites = ("tile-8", "tile-16", "tile-32", "block-8", "block-16", "block-32", "tlut-16")
    required = {f"{suite}-{i}" for suite in suites for i in range(12)}
    cases = manifest["cases"]
    if len(cases) != len(required) or {row["case"] for row in cases} != required:
        raise ValueError("incomplete transfer manifest")
    ram = bytearray(4 << 20)
    ram[0x200000:0x240000] = bytes(range(256)) * 1024
    failures = {}
    passed = Counter()
    for case in cases:
        name = case["case"]
        commands = bytes.fromhex(case["commands"]) + SYNC
        try:
            data = run(runner, commands, ram, bytes(4096), expected_tmem=case["tmem_sha256"])
            if data != ram:
                raise ValueError("transfer mutated RDRAM")
        except ValueError as exc:
            failures[name] = str(exc)
        else:
            passed[name.rsplit("-", 1)[0]] += 1
    return dict(runner_sha256=sha256(runner.read_bytes()).hexdigest(),
                passed=sum(passed.values()), by_suite=passed, failed=failures)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runner", type=Path)
    args = parser.parse_args()
    result = replay(args.runner.resolve())
    print(json.dumps(result, indent=2))
    raise SystemExit(int(bool(result["failed"])))
