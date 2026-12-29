"""Offline N64P discovery and scoring of serialized SI write addresses."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import secrets
import struct
import subprocess
import tempfile
import zlib

from check_advance import PAIR, check

BASES = (0x002B0100, 0x002DFFC0, 0x003107C0, 0x00284040)
MARKER = 0x00275480
MAGIC = 0x41445631
KEYS = [(cid, i) for cid, n in enumerate((3, 17, 17, 17, 17, 3), 2830) for i in range(n)]
PREDICTIONS = {"base": 0, "last_beat": 56, "end": 64}
PHASES = {"complete": 8, "late": 12, "ack": 15, "delayed": 16}
LIMIT = 50_000_000


def require(condition, message):
    if not condition:
        raise ValueError(message)


def packet(blob, nonce, reset=1):
    count = len(KEYS)
    require(reset in (0, 1) and 0 < nonce < 2**64 and nonce >> 32 and nonce & 0xffffffff,
            "invalid reset or nonce")
    require(len(blob) == 56+40*count and blob[-8:-4] == b"END!", "invalid packet length or end")
    require(zlib.crc32(blob[:-4]) == int.from_bytes(blob[-4:], "big"), "bad packet CRC")
    require(struct.unpack_from(">3IQ7I", blob) == (
        0x4e363450, 1, len(blob), nonce, reset, 8 << 20, count, 0, count+1, 0, 0),
        "bad header or reset")
    words = []
    for j, key in enumerate(KEYS):
        row = struct.unpack_from(">8IQ", blob, 48+40*j)
        require(row[:6] == (j+1, *key, 0, 0, 0) and row[7:] == (0, nonce),
                f"wrong discovery schema at {key}")
        words.append(row[6])
    return words


def diagnose(words):
    require(len(words) == len(KEYS) and all(type(w) is int and 0 <= w < 2**32 for w in words),
            "bad SI observation array")
    failures = []
    if words[:3] != [MAGIC, 0, 0]:
        failures.append(2830)
    trials = []
    for i, base in enumerate(BASES):
        row = words[3+17*i:20+17*i]
        bracket = {(1, 1): "busy", (1, 4096): "boundary",
                   (4096, 4096): "complete"}.get((row[3], row[5]))
        controls = (row[:3] == [0, 0, base] and bracket is not None and row[6:8] == [4096, 2]
                    and row[9:12] == [0x1357, 0x2468, 0] and row[13:15] == [0, 0])
        if not controls:
            failures.append(2831+i)
        trials.append(dict(case=2831+i, base=base, controls=controls, bracket=bracket,
                           early=row[4], offsets={p: row[j]-base for p, j in PHASES.items()}))
    if words[-3:] != [MARKER, 0, 0]:
        failures.append(2835)
    errors = None
    if not failures:
        errors = {name: {p: sum(t["offsets"][p] != delta for t in trials) for p in PHASES}
                  for name, delta in PREDICTIONS.items()}
    matches = [k for k, counts in (errors or {}).items() if not any(counts.values())]
    return dict(valid=not failures, failed_cases=failures, words=words, trials=trials,
                differences=errors, matches=matches, unresolved_transfers=4)


def decode(log, nonce, warm=True):
    require(log.startswith(b"RATTLEN64_PIPELINE enabled\n") and b"NEMU64_ERROR" not in log,
            "missing pipeline mode or runner fault")
    lines = log.splitlines()
    primers = [i for i, line in enumerate(lines) if line.startswith(b"RATTLEN64_WARM_PRIMER")]
    parts = [i for i, line in enumerate(lines) if line.startswith(b"N64P ")]
    done = [i for i, line in enumerate(lines) if line.startswith(b"NEMU64_DONE")]
    require(parts and parts == list(range(parts[0], parts[-1]+1)) and len(done) == 1
            and done[0] > parts[-1] and len(primers) == int(warm), "bad session boundaries")
    primer_steps = None
    if warm:
        m = re.fullmatch(rb"RATTLEN64_WARM_PRIMER steps=(\d+)", lines[primers[0]])
        require(primers[0] < parts[0] and m and 0 < int(m[1]) <= LIMIT, "bad warm primer")
        primer_steps = int(m[1])
    m = re.match(rb"NEMU64_DONE reason=emux_exit steps=(\d+) ", lines[done[0]])
    require(m and 0 < int(m[1]) <= LIMIT, "missing clean bounded exit")
    blob = bytes.fromhex(b"".join(lines[i][5:] for i in parts).decode("ascii"))
    return dict(steps=int(m[1]), primer_steps=primer_steps,
                **diagnose(packet(blob, nonce, int(warm))))


def run(runner, images, out, warm=True):
    out.mkdir(exist_ok=False, parents=True)
    results = {}
    for name in PAIR:
        rom = check(images / name)
        require(len(rom) == 0x101000 and rom[:4] == bytes.fromhex("80371240"), "bad image")
        nonce = ((1+secrets.randbelow(0xffffffff)) << 32) | (1+secrets.randbelow(0xffffffff))
        meta = dict(profile=name, nonce=f"{nonce:016x}", domain="I_boot", memory_bytes=8 << 20,
                    controller_inputs="none", reset="warm" if warm else "cold", pipeline=True,
                    max_steps=LIMIT, rom_sha256=hashlib.sha256(rom).hexdigest(),
                    runner_sha256=hashlib.sha256(runner.read_bytes()).hexdigest())
        (out / (name+".json")).write_text(json.dumps(meta, indent=2)+"\n")
        with tempfile.TemporaryDirectory() as tmp:
            boot = Path(tmp) / "boot.z64"
            with boot.open("wb") as f:
                f.write(rom)
                f.seek(0x03f00fc0)
                f.write(nonce.to_bytes(8, "big"))
            proc = subprocess.run([runner.resolve(), boot, str(LIMIT), "--pipeline"],
                                  stdout=subprocess.PIPE, timeout=120)
        (out / (name+".log")).write_bytes(proc.stdout)
        proc.check_returncode()
        results[name] = dict(**meta, **decode(proc.stdout, nonce, warm))
    (out / "results.json").write_text(json.dumps(results, indent=2)+"\n")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("runner", "images", "out"):
        parser.add_argument("--" + arg, type=Path, required=True)
    parser.add_argument("--cold", action="store_true", help="use a runner without the warm primer")
    args = parser.parse_args()
    outputs = run(args.runner, args.images, args.out, not args.cold)
    for label, result in outputs.items():
        print(label, "failed cases", result["failed_cases"], "matching predictions", result["matches"])
    raise SystemExit(int(any(not r["valid"] for r in outputs.values())))
