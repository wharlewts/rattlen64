#!/usr/bin/env python3
"""Build and validate a finite bank/pattern matrix using N64Memtest's kernel."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

SOURCE_REVISION = "6335761101244ae4708393596ed8ebb1396585e8"
CASE = re.compile(r"^RN64_MEMTEST_CASE bank=(\d+) pattern=(\d+) fail=([0-9a-fA-F]{8}) restore=(\d+)$", re.M)
DONE = re.compile(r"^RN64_MEMTEST_DONE cases=(\d+) bytes=(\d+) failures=(\d+)$", re.M)
EXIT = re.compile(r"^NEMU64_DONE reason=(\S+) steps=(\d+) .*", re.M)
EXPECTED_CASES = [(bank, pattern) for bank in range(8) for pattern in range(18)]
ROOT = Path(__file__).resolve().parents[2]


def build(source, sdk, output):
    output.mkdir(parents=True, exist_ok=False)
    kernel = subprocess.check_output(
        ["git", "-C", str(source), "show", f"{SOURCE_REVISION}:mem_tests.S"])
    (output / "mem_tests.S").write_bytes(kernel)
    (output / "main.c").write_bytes(
        (ROOT / "tests/external_suites/homebrew/memtest_matrix.c").read_bytes())
    (output / "Makefile").write_text(
        "BUILD_DIR = build\n"
        "all: memtest-matrix.z64\n"
        "include $(N64_INST)/include/n64.mk\n"
        "memtest-matrix.z64: N64_ROM_TITLE = \"RN64 Memtest Matrix\"\n"
        "build/memtest-matrix.elf: build/main.o build/mem_tests.o\n"
    )
    subprocess.run(["make", "-C", str(output), "memtest-matrix.z64"],
                   env={**os.environ, "N64_INST": str(sdk)}, check=True)
    print(f"Kernel SHA-256: {sha256(kernel).hexdigest()}")


def verdict(text, pipeline):
    has_pipeline = text.startswith("RATTLEN64_PIPELINE enabled\n")
    exits = list(EXIT.finditer(text))
    if has_pipeline != pipeline or "NEMU64_ERROR" in text or len(exits) != 1:
        return {"status": "ERROR", "detail": "missing exit or runner mode mismatch"}
    case_matches = list(CASE.finditer(text))
    cases = [(int(bank), int(pattern), int(addr, 16), int(restore))
             for bank, pattern, addr, restore in (match.groups() for match in case_matches)]
    errors = [{"bank": bank, "pattern": pattern, "fail_address": f"0x{address:08x}",
               "restore_errors": restore}
              for bank, pattern, address, restore in cases if address or restore]
    done = list(DONE.finditer(text))
    reason, steps = exits[0].groups()
    result = {"steps": int(steps), "completed_cases": len(cases),
              "failures": errors, "status": "INCOMPLETE"}
    if (reason != "emux_exit" or [(a, b) for a, b, _, _ in cases] != EXPECTED_CASES
            or len(done) != 1 or not case_matches[-1].end() < done[0].start() < exits[0].start()):
        return result
    count, tested_bytes, failures = map(int, done[0].groups())
    if (count, tested_bytes, failures) != (len(EXPECTED_CASES), len(EXPECTED_CASES) * 8192, len(errors)):
        return result
    return {**result, "status": "FAIL" if errors else "PASS", "bytes": tested_bytes}


def run(runner, rom, output, steps, timeout):
    output.mkdir(parents=True, exist_ok=False)

    def replay(pipeline):
        mode = "pipeline" if pipeline else "default"
        command = [str(runner), str(rom), str(steps)]
        if pipeline:
            command.append("--pipeline")
        log = output / f"{mode}.log"
        with log.open("wb") as stream:
            try:
                process = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT,
                                         timeout=timeout)
            except subprocess.TimeoutExpired:
                return {"mode": mode, "status": "TIMEOUT"}
        raw = log.read_bytes()
        result = verdict(raw.decode(errors="replace"), pipeline)
        if process.returncode:
            result = {**result, "status": "ERROR", "exit_code": process.returncode}
        return {"mode": mode, "log_sha256": sha256(raw).hexdigest(), **result}

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(replay, [False, True]))
    receipt = {"source_revision": SOURCE_REVISION, "rom_sha256": sha256(rom.read_bytes()).hexdigest(),
               "runner_sha256": sha256(runner.read_bytes()).hexdigest(),
               "step_budget": steps, "results": results}
    (output / "results.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(results, indent=2))
    return int(any(result["status"] != "PASS" for result in results))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    b = subs.add_parser("build")
    b.add_argument("source", type=Path)
    b.add_argument("sdk", type=Path)
    b.add_argument("out", type=Path)
    r = subs.add_parser("run")
    r.add_argument("runner", type=Path)
    r.add_argument("rom", type=Path)
    r.add_argument("out", type=Path)
    r.add_argument("--steps", type=int, default=250_000_000)
    r.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()
    if args.action == "build":
        build(args.source.resolve(), args.sdk.resolve(), args.out.resolve())
        return 0
    if args.steps < 1 or args.timeout < 1:
        parser.error("step budget and timeout must be positive")
    return run(args.runner.resolve(), args.rom.resolve(), args.out.resolve(), args.steps, args.timeout)


if __name__ == "__main__":
    raise SystemExit(main())
