"""Offline differential checks for the actual ADD.S, SUB.S, ADD.D and SUB.D helpers."""

import argparse
import hashlib
import json
import os
import random
import runpy
import shutil
import struct
import subprocess
import tempfile
from collections import Counter
from itertools import product
from pathlib import Path

from oracle import DOUBLE, SINGLE

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PIN = "663756dba283918cd003a066ea365bd0aba50a41"
SEED = 0x61ADD
MODES = list(product((False, True), range(4), (False, True)))
PAIR = struct.Struct("<QQ")
RESULT = struct.Struct("<QI")


def sources(pinned):
    result = {}
    for stem in ("lib", "f64"):
        path = f"crates/bits/src/{stem}.rt"
        if pinned:
            result[stem] = subprocess.check_output(
                ["git", "--no-replace-objects", "show", f"{PIN}:{path}"], cwd=ROOT
            ).decode()
        else:
            result[stem] = (ROOT / path).read_text()
    return result


def compile_driver(tmp, source):
    rust = runpy.run_path(str(HERE.parent / "window53/check.py"))["rust"]
    (tmp / "f64.rs").write_text(rust(source["f64"]))
    (tmp / "main.rs").write_text(
        rust(source["lib"]) + "\n" + (HERE / "driver.rs").read_text()
    )
    binary = tmp / "check"
    subprocess.run(
        [
            os.environ.get("RUSTC")
            or shutil.which("rustc")
            or str(Path.home() / ".cargo/bin/rustc"),
            "--edition=2021",
            "-O",
            "-C",
            "overflow-checks=yes",
            "main.rs",
            "-o",
            str(binary),
        ],
        cwd=tmp,
        check=True,
    )
    return binary


def magnitudes(fmt, count):
    m = fmt.unit
    high = fmt.last_exponent
    midpoint = high // 2
    exponents = {
        0,
        1,
        2,
        fmt.fraction,
        fmt.fraction + 1,
        midpoint - 1,
        midpoint,
        midpoint + 1,
        high - 1,
        high,
    }
    tails = {0, 1, 2, m // 2 - 1, m // 2, m // 2 + 1, m - 2, m - 1}
    edge = [e * m + t for e, t in product(exponents, tails)]
    pairs = set(product(edge, repeat=2))
    for e in range(1, high + 1):
        base = e * m
        pairs.update(
            [
                (base, base),
                (base, base - 1),
                (base + 1, base),
                (base + m - 1, base + m - 2),
                (base, 1),
                (fmt.infinity - 1, base),
            ]
        )
        if e >= 2:
            # Half the spacing above base equals 2^(e-2) minimum subnormals.
            power = e - 2
            half = (
                (1 << power) if power < fmt.fraction else (power - fmt.fraction + 1) * m
            )
            for tail, offset in product((0, 1, m - 1), (-1, 0, 1)):
                pairs.add((base + tail, half + offset))
    rng = random.Random(SEED + fmt.width)
    for _ in range(count):
        pairs.add((rng.randrange(fmt.infinity), rng.randrange(fmt.infinity)))
    return sorted(pairs)


def actual(binary, fmt, pairs):
    packet = b"".join(PAIR.pack(a, b) for a, b in pairs)
    raw = subprocess.check_output([str(binary), str(fmt.width)], input=packet)
    if len(raw) != len(pairs) * len(MODES) * RESULT.size:
        raise ValueError("incomplete helper output")
    return RESULT.iter_unpack(raw)


def witness(fmt, a, b, mode, expected, observed):
    sub, rm, fs = mode
    return {
        "width": fmt.width,
        "a": hex(a),
        "b": hex(b),
        "op": "sub" if sub else "add",
        "rm": rm,
        "fs": fs,
        "expected": list(map(hex, expected)),
        "observed": list(map(hex, observed)),
    }


def sweep(binary, fmt, count):
    pairs = magnitudes(fmt, count)
    digest = hashlib.sha256()
    flags = Counter()
    bad = 0
    samples = []
    for i in range(0, len(pairs), 1024):
        signed = [
            (a + s, b + t)
            for a, b in pairs[i : i + 1024]
            for s, t in product((0, fmt.sign), repeat=2)
        ]
        observed = actual(binary, fmt, signed)
        for a, b in signed:
            digest.update(PAIR.pack(a, b))
            for mode in MODES:
                expected = fmt.evaluate(a, b, *mode)
                flags[hex(expected[1])] += 1
                value = next(observed)
                if value != expected:
                    bad += 1
                    if len(samples) < 6:
                        samples.append(witness(fmt, a, b, mode, expected, value))
    return {
        "width": fmt.width,
        "magnitudes": len(pairs),
        "signed_pairs_sha256": digest.hexdigest(),
        "checks": sum(flags.values()),
        "expected_flags": dict(flags),
        "mismatches": bad,
        "examples": samples,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pinned", action="store_true", help="Read bits source at " + PIN)
    ap.add_argument(
        "--random",
        type=int,
        default=8192,
        help="Additional random magnitude pairs per width",
    )
    args = ap.parse_args()
    if args.random < 0:
        ap.error("negative sample count")
    source = sources(args.pinned)
    report = {
        "source": {
            k: hashlib.sha256(v.encode()).hexdigest() for k, v in source.items()
        },
        "seed": SEED,
        "random": args.random,
    }
    with tempfile.TemporaryDirectory() as d:
        binary = compile_driver(Path(d), source)
        report["results"] = [
            sweep(binary, fmt, args.random) for fmt in (SINGLE, DOUBLE)
        ]
    print(json.dumps(report, indent=2))
    raise SystemExit(int(any(row["mismatches"] for row in report["results"])))


if __name__ == "__main__":
    main()
