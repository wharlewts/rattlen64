"""Host-only boundary checks for f64_cvt_w_d_ex and f64_mul_ex."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1] / "crates/bits/src"
MUTATIONS = {
    "drop-right-sign": ("let sign = f64_sign(a) ^ f64_sign(b);\n    if (f64_is_inf(a) && f64_is_zero(b))",
                        "let sign = f64_sign(a);\n    if (f64_is_inf(a) && f64_is_zero(b))"),
    "reject-before-rounding": ("mag <= 0x8000_0000", "mag <= 0x8000_0000 && frac == 0"),
    "lose-inexact": ("(0u32.wrapping_sub(mag as u32)) as i32, exc",
                     "(0u32.wrapping_sub(mag as u32)) as i32, 0"),
    "exclude-even-tie": ("g >= 72_057_594_037_927_932", "g > 72_057_594_037_927_932"),
    "include-outward-tie": ("g >= 72_057_594_037_927_929", "g >= 72_057_594_037_927_928"),
    "lose-underflow": ("(f64_flush_tiny(sign, rm), FP_EXC_U | FP_EXC_I)",
                       "(f64_flush_tiny(sign, rm), FP_EXC_I)"),
}


def build(folder, mutant=None):
    # Same host projection as tools/verify_cleanroom/arithmetic_mutations.py.
    for stem in ("lib", "f64"):
        src = (SRC / (stem + ".rt")).read_text()
        src = re.sub(r"(?m)^ghost \{ from [^{}]*\};\n", "", src)
        src = re.sub(r"(?m)^#!\[.*?\]\n|^ +ensures \{[^{}]*\}\n", "", src)
        if stem == "lib":
            src += "\n" + (HERE / "exact_edges.rs").read_text()
        elif mutant:
            old, new = MUTATIONS[mutant]
            if src.count(old) != 1:
                raise ValueError(f"ambiguous or missing mutation {mutant}")
            src = src.replace(old, new)
        (folder / (stem + ".rs")).write_text(src)
    exe = folder / "edges"
    subprocess.run([os.environ.get("RUSTC", "rustc"), "--edition=2021", "-O",
                    "-C", "overflow-checks=yes", "lib.rs", "-o", exe], cwd=folder, check=True)
    return exe


def shard(exe, lane):
    digest = sha256()
    size = 0
    with tempfile.TemporaryFile() as log:
        with subprocess.Popen([exe, str(lane)], stdout=subprocess.PIPE, stderr=log) as proc:
            while chunk := proc.stdout.read(1 << 18):
                size += len(chunk)
                digest.update(chunk)
        log.seek(0)
        message = log.read().decode()
    if proc.returncode:
        raise RuntimeError(message)
    counts = list(map(int, message.split()))
    expected = 131072 + 4 * (lane == 0)
    if (len(counts) != 8 or sum(counts[:4]) != expected or sum(counts[4:]) != 786432
            or size != 30 * sum(counts)):
        raise ValueError(f"unexpected lane {lane} bytes={size} counts={counts}")
    return digest.digest(), counts


def check(exe, jobs):
    start = time.monotonic()
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        rows = list(pool.map(lambda lane: shard(exe, lane), range(64)))
    digest = sha256(b"".join(h for h, _ in rows)).hexdigest()
    counts = list(map(sum, zip(*(c for _, c in rows))))
    if digest != "4c3f0be79a3906bf77c66f84e4d6c68401e41eac25e8caae4d38bdf820757b56":
        raise ValueError(f"unexpected stream {digest}")
    if counts[:4] != [4, 5242878, 3145730, 0]:
        raise ValueError(counts)
    print(f"jobs={jobs} seconds={time.monotonic()-start:.3f} counts={counts} sha256={digest}")
    return digest


def controls(folder):
    for name in MUTATIONS:
        exe = build(folder, name)
        run = subprocess.run([exe, "0"], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        witness = re.search(rb"a=[0-9a-f]{16} b=[0-9a-f]{16} rm=[0-3] fs=[^\n]+", run.stderr)
        if run.returncode == 0 or not witness:
            raise ValueError(f"{name} survived or failed without a witness: {run.stderr!r}")
        print(name, witness[0].decode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, nargs="+", default=[1])
    parser.add_argument("--mutate", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        exe = build(folder)
        if len({check(exe, n) for n in args.jobs}) != 1:
            raise ValueError("stream changed with parallelism")
        if args.mutate:
            controls(folder)


if __name__ == "__main__":
    main()
