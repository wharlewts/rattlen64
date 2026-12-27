"""Exercise the local N64P v1 Compare boundary image in pipeline mode.

One cold emulated boot per offset and mode. The control word goes in the
cartridge extension, preserving every byte of the original test program.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import zlib

IMAGE = "de74aca06593b878e9cbb637bdc27bfdacbe4aa18cdc54544ce4e4b071b75c7e"
PARAM = 0x03F00FC8  # Guest address 0xB3F00FC8.


def evaluate(log, offset, limit):
    done = re.findall(r"^NEMU64_DONE reason=(\w+) steps=(\d+) ", log, re.M)
    if len(done) != 1 or not log.startswith("RATTLEN64_PIPELINE enabled\n") or "NEMU64_ERROR" in log:
        raise ValueError("missing unique pipeline termination")
    reason, steps = done[0][0], int(done[0][1])
    if reason == "budget" and steps == limit:
        return dict(status="budget", steps=steps)
    if reason != "emux_exit" or not 0 < steps <= limit:
        raise ValueError("unexpected termination")
    lines = re.findall(r"^N64P ([0-9a-fA-F]{64})$", log, re.M)
    if len(lines) != 3 or len(re.findall(r"^N64P\b", log, re.M)) != 3:
        raise ValueError("missing final N64P record")
    raw = bytes.fromhex("".join(lines))
    words = struct.unpack(">24I", raw)
    if zlib.crc32(raw[:-4]) != words[23]:
        raise ValueError("invalid N64P checksum")
    if (words[:3] != (0x4E363450, 1, 96) or words[12:15] != (1, 542, 0)
            or words[22] != 0x454E4421):
        raise ValueError("invalid N64P case or marker")
    expected, observed, target, count = words[16:20]
    failed = re.findall(r"Timing: Failed ([01]) of 1 tests", log)
    if expected != (offset - 2) // 3 or failed not in (["0"], ["1"]):
        raise ValueError("unexpected offset or missing timing summary")
    ok = (failed == ["0"] and words[15] == 0 and expected == observed
          and count >= target and not re.search(r"^Test .* failed", log, re.M))
    return dict(status="pass" if ok else "fail", steps=steps,
                expected=expected, observed=observed, target=target, count=count)


def sweep(args):
    data = args.rom.read_bytes()
    if hashlib.sha256(data).hexdigest() != IMAGE:
        raise ValueError("wrong boundary image")
    prefix = hashlib.sha256(data)
    prefix.update(bytes(PARAM - len(data)))
    runner = args.runner.resolve()
    args.out.mkdir(parents=True, exist_ok=False)
    meta = dict(source_sha256=IMAGE, runner_sha256=hashlib.sha256(runner.read_bytes()).hexdigest(),
                domain="I_boot", controllers="none", reset="cold IPL3", memory_bytes=8 << 20,
                timing="UNPINNED", max_steps=args.steps, first=args.first, last=args.last)
    (args.out / "manifest.json").write_text(json.dumps(meta, indent=2) + "\n")

    def point(pair):
        offset, mode = pair
        control = struct.pack(">I", (offset << 8) | mode)
        sha = prefix.copy()
        sha.update(control)
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "grid.z64"
            with image.open("wb") as f:
                f.write(data)
                f.seek(PARAM)
                f.write(control)
            run = subprocess.run([runner, image, str(args.steps), "--pipeline"], capture_output=True,
                                 check=True, text=True, timeout=args.timeout)
        verdict = evaluate(run.stdout, offset, args.steps)
        return dict(offset=offset, mode=mode, sha256=sha.hexdigest(), log=run.stdout, **verdict)

    totals = Counter()
    pairs = [(i, m) for i in range(args.first, args.last + 1) for m in range(3)]
    with ThreadPoolExecutor(args.workers) as pool, (args.out / "points.jsonl").open("w") as f:
        for idx, row in enumerate(pool.map(point, pairs), 1):
            totals[row["status"]] += 1
            print(json.dumps(row), file=f, flush=True)
            if idx % 300 == 0:
                print(idx, dict(totals), flush=True)
    (args.out / "summary.json").write_text(json.dumps(totals, indent=2) + "\n")
    print(dict(totals))
    return totals["pass"] == len(pairs)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("runner", "rom", "out"):
        ap.add_argument("--" + name, type=Path, required=True)
    ap.add_argument("--first", type=int, default=2)
    ap.add_argument("--last", type=int, default=27)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--steps", type=int, default=5_000_000)
    ap.add_argument("--timeout", type=int, default=120)
    args = ap.parse_args()
    if not 2 <= args.first <= args.last <= 2000 or min(args.steps, args.timeout, args.workers) < 1:
        ap.error("need 2 <= first <= last <= 2000 and positive step, timeout and worker limits")
    raise SystemExit(int(not sweep(args)))


if __name__ == "__main__":
    main()
