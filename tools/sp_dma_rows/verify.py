"""Build and check the alternate service models in fresh scratch directories."""
import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess

import oracle
from stage_rows import HERE, MODES, stage


def build(path):
    subprocess.run(["cargo-rattle", "build", "--release"], cwd=path, check=True)
    return path / "target/release/nemu64_runner"


def verify(root, mode):
    stage(root, mode)
    tools = root / "tools"
    smoke = subprocess.check_output([build(tools / "selftest")], text=True, timeout=30)
    if smoke.strip() != "off=true mmio=true fifo=true edge=true overflow=true lengths=true":
        raise RuntimeError(f"{mode} failed positive checks")
    data = subprocess.check_output([build(tools / "matrix")], timeout=60)
    count = oracle.check(mode, io.StringIO(data.decode()))
    pins = json.loads((HERE / "replay.json").read_text())
    if sha256(data).hexdigest() != pins["matrix"][mode]:
        raise RuntimeError(f"unexpected {mode} matrix hash")
    runner = build(tools / mode)
    print(mode, count, "requests in both directions", sha256(data).hexdigest(),
          "runner", sha256(runner.read_bytes()).hexdigest(), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fresh_directory", type=Path)
    parser.add_argument("--mode", choices=MODES, action="append")
    args = parser.parse_args()
    for item in args.mode or MODES:
        verify(args.fresh_directory.resolve() / item, item)
