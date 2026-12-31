#!/usr/bin/env python3
"""Replay EEPROM write state discovery against fresh emulated save media."""

import argparse
import hashlib
import json
from pathlib import Path
import secrets
import subprocess
import tempfile

import run

GROUP = "next_eeprom"
OPERATIONS = (
    "initial_info", "initial_alias_read", "first_write", "immediate_info",
    "immediate_read", "competing_write", "info_0ms", "info_1ms",
    "info_2ms", "info_4ms", "info_6ms", "info_8ms", "info_16ms",
    "info_32ms", "info_50ms", "final_read", "final_alias_read",
)


def replay(runner, image, pipeline, capacity):
    rom = image.read_bytes()
    if len(rom) != 0x101000 or rom[:4] != bytes.fromhex("80371240"):
        raise ValueError("invalid EEPROM probe image")
    nonce = secrets.randbits(64) or 1
    with tempfile.TemporaryDirectory(prefix="eeprom-probe-") as tmp:
        path = Path(tmp) / "probe.z64"
        with path.open("wb") as handle:
            handle.write(rom)
            handle.seek(0x03F00FC0)
            handle.write(nonce.to_bytes(8, "big"))
        cmd = [runner, path, str(run.LIMIT)]
        if pipeline:
            cmd.append("--pipeline")
        if capacity == 16:
            cmd.append("--eeprom-16k")
        output = subprocess.check_output(cmd, timeout=120, cwd=tmp)
    if output.startswith(b"RATTLEN64_PIPELINE enabled\n") != pipeline:
        raise ValueError("runner timing mode mismatch")

    # Standard N64P transport and CRC, with the EEPROM-specific record layout.
    count = len(OPERATIONS)
    run.GROUPS[GROUP] = (1530, 1531, [1, count, count])
    try:
        steps, rows = run.decode(GROUP, nonce, output)
    finally:
        del run.GROUPS[GROUP]
    if rows[0][6:8] != (0, count):
        raise ValueError("guest did not complete all EEPROM transfers")
    transfers = {}
    for operation, timing, payload in zip(OPERATIONS, rows[1:count + 1], rows[count + 1:], strict=True):
        elapsed, rx = timing[6:8]
        expected_length = 3 if "info" in operation else 8 if "read" in operation else 1
        if rx != expected_length:
            raise ValueError(f"{operation}: unexpected receive header {rx:#x}")
        transfers[operation] = {
            "count_ticks": elapsed,
            "reply": f"{payload[6]:08x}{payload[7]:08x}"[:2 * rx],
        }
    for operation in ("initial_info", "info_50ms"):
        if transfers[operation]["reply"] != ("008000" if capacity == 4 else "00c000"):
            raise ValueError(f"{operation}: EEPROM identity or ready control failed")
    return dict(pipeline=pipeline, capacity_kbit=capacity, steps=steps, transfers=transfers,
                rom_sha256=hashlib.sha256(rom).hexdigest(),
                runner_stdout_sha256=hashlib.sha256(output).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runner", type=Path)
    parser.add_argument("image", type=Path)
    args = parser.parse_args()
    runner = args.runner.resolve()
    report = {
        "schema": 1,
        "source": "emulator discovery",
        "runner_sha256": hashlib.sha256(runner.read_bytes()).hexdigest(),
        "runs": [replay(runner, args.image.resolve(), pipeline, capacity)
                 for pipeline in (False, True) for capacity in (4, 16)],
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
