"""Run the pinned nemu64-test base image once and check its complete transcript."""

import argparse
import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROM_SHA256 = "1cb29b9b005fe940305f37295bb0153dbf44b3a2805a2a2fa1253fba82abb314"
LIMIT = 500_000_000


def check(log):
    lines = log.splitlines()
    if not lines or "NEMU64_ERROR" in log or log.count("NEMU64_DONE") != 1:
        raise ValueError("missing or repeated termination")
    done = re.fullmatch(
        r"NEMU64_DONE reason=emux_exit steps=(\d+) final_pc=0x[\da-fA-F]+ status=0x[\da-fA-F]+ cause=0x[\da-fA-F]+ epc=0x[\da-fA-F]+",
        lines[-1],
    )
    if not done or not 0 < int(done[1]) <= LIMIT:
        raise ValueError("abnormal termination or step limit exceeded")
    summaries = [line for line in lines if line.startswith("Finished in ")]
    if len(summaries) != 1 or not re.fullmatch(
        r"Finished in [0-9]+(?:\.[0-9]+)?s\. Base: Failed 0 of 4742 tests \(100% success rate\)",
        summaries[0],
    ):
        raise ValueError("missing, unexpected or failing base summary")
    if re.search(r"^Test '.*' .*failed(?: with exception)?:", log, re.M):
        raise ValueError("individual failure despite clean summary")
    tests = [line for line in lines if line.startswith("Running MI Repeat: ")]
    if len(tests) != 32 or len(set(tests)) != 32:
        raise ValueError("expected 32 distinct MI Repeat registrations")
    return int(done[1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument(
        "--runner", type=Path, default=Path("target/release/nemu64_runner")
    )
    args = parser.parse_args()
    if hashlib.sha256(args.rom.read_bytes()).hexdigest() != ROM_SHA256:
        raise ValueError("expected base image SHA-256 " + ROM_SHA256)
    print(
        "Runner SHA-256",
        hashlib.sha256(args.runner.read_bytes()).hexdigest(),
        file=sys.stderr,
    )
    process = subprocess.run(
        [args.runner.resolve(), args.rom.resolve(), str(LIMIT)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=150,
    )
    sys.stdout.buffer.write(process.stdout)
    process.check_returncode()
    steps = check(process.stdout.decode())
    print(f"Passed 4742 base cases in {steps} steps", file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
