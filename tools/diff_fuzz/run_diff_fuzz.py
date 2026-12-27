#!/usr/bin/env python3
"""High-throughput parallel differential fuzzer for rattlen64 (VR4300i + COP1 FPU + RSP VU).

Tracks:
  1. RSP Vector Unit (`crates/rsp`) vs. independent `parallel-rsp` C++ oracle (192k+ vectors)
  2. VR4300i COP1 f32/f64 soft-float + conversions (`crates/bits`) vs. C <fenv.h>/SSE2 + FTZ oracle (240k+ vectors)
  3. VR4300i unaligned load/store + 64-bit ALU/shift/mul/div (`crates/vr4300`) vs. ares/VR4300 C oracle (130k+ vectors)

Isolation guarantee:
  Copies crates read-only into an isolated `/tmp/diff_fuzz_build_<pid>/` directory, builds all harnesses there,
  never touches the source `crates/` directory, and removes `/tmp/diff_fuzz_build_<pid>/` on exit.
"""

import argparse
import concurrent.futures
import json
import os
import random
import shutil
import struct
import subprocess
import sys
import time
from collections import defaultdict

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

RSP_BASE_OPCODES = [
    (0x00, "VMULF"), (0x01, "VMULU"), (0x02, "VRNDP"), (0x03, "VMULQ"),
    (0x04, "VMUDL"), (0x05, "VMUDM"), (0x06, "VMUDN"), (0x07, "VMUDH"),
    (0x08, "VMACF"), (0x09, "VMACU"), (0x0A, "VRNDN"), (0x0B, "VMACQ"),
    (0x0C, "VMADL"), (0x0D, "VMADM"), (0x0E, "VMADN"), (0x0F, "VMADH"),
    (0x10, "VADD"),  (0x11, "VSUB"),  (0x13, "VABS"),  (0x14, "VADDC"),
    (0x15, "VSUBC"), (0x1D, "VSAR"),
    (0x20, "VLT"),   (0x21, "VEQ"),   (0x22, "VNE"),   (0x23, "VGE"),
    (0x24, "VCL"),   (0x25, "VCH"),   (0x26, "VCR"),   (0x27, "VMRG"),
    (0x28, "VAND"),  (0x29, "VNAND"), (0x2A, "VOR"),   (0x2B, "VNOR"),
    (0x2C, "VXOR"),  (0x2D, "VNXOR"),
    (0x30, "VRCP"),  (0x31, "VRCPL"), (0x32, "VRCPH"), (0x33, "VMOV"),
    (0x34, "VRSQ"),  (0x35, "VRSQL"), (0x36, "VRSQH"), (0x37, "VNOP"),
]
# Append to preserve the seed stream for the original 44 function codes.
# These are decoder labels. The oracle treats the first 19 as RSP_RESERVED
# and 0x3f as VNOP, as in parallel-rsp's rsp_jit.cpp dispatch table.
RSP_UNDOCUMENTED_OPCODES = [
    (0x12, "VSUT"),  (0x16, "VADDB"), (0x17, "VSUBB"), (0x18, "VACCB"),
    (0x19, "VSUCB"), (0x1A, "VSAD"),  (0x1B, "VSAC"),  (0x1C, "VSUM"),
    (0x1E, "V30"),   (0x1F, "V31"),   (0x2E, "V46"),   (0x2F, "V47"),
    (0x38, "VEXTT"), (0x39, "VEXTQ"), (0x3A, "VEXTN"), (0x3B, "V59"),
    (0x3C, "VINST"), (0x3D, "VINSQ"), (0x3E, "VINSN"), (0x3F, "VNULL"),
]
RSP_OPCODES = RSP_BASE_OPCODES + RSP_UNDOCUMENTED_OPCODES
RSP_NAME_BY_FUNCT = {f: n for f, n in RSP_OPCODES}
RSP_DIV_FUNCTS = {0x30, 0x31, 0x32, 0x33, 0x34, 0x35, 0x36}


def run_cmd(cmd, cwd=None, env=None):
    res = subprocess.run(cmd, cwd=cwd, env=env, text=True, capture_output=True)
    if res.returncode != 0:
        raise RuntimeError(
            f"Command failed ({res.returncode}): {' '.join(cmd)}\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        )
    return res


def setup_isolated_build(build_dir: str, crates_dir: str, parallel_rsp_dir: str):
    """Copy committed crates into isolated build_dir and compile all 3 Rattle + C/C++ oracle binaries."""
    os.makedirs(build_dir, exist_ok=True)
    iso_crates = os.path.join(build_dir, "crates")
    os.makedirs(iso_crates, exist_ok=True)

    for crate in ("bits", "bus", "rsp", "vr4300"):
        src = os.path.join(crates_dir, crate)
        dst = os.path.join(iso_crates, crate)
        shutil.copytree(
            src,
            dst,
            ignore=shutil.ignore_patterns("target", ".git", "__pycache__"),
        )

    # Create 3 isolated Rattle harness packages
    def make_rattle_pkg(name: str, src_rt: str, deps: list, pkgs: dict):
        pkg_dir = os.path.join(build_dir, name)
        os.makedirs(os.path.join(pkg_dir, "src"), exist_ok=True)
        shutil.copy2(os.path.join(SCRIPT_DIR, src_rt), os.path.join(pkg_dir, "src", "main.rt"))
        manifest = {
            "name": name,
            "version": "0.1.0",
            "crates": {name: {"path": ".", "deps": ["std"] + deps}},
            "packages": {k: {"version": "0.1.0", "path": v} for k, v in pkgs.items()},
        }
        with open(os.path.join(pkg_dir, "Rattle.json"), "w") as f:
            json.dump(manifest, f, indent=2)
        return pkg_dir

    rsp_pkg = make_rattle_pkg(
        "rattle_rsp_fuzz",
        "rattle_rsp_fuzz.rt",
        ["rattlen64_rsp"],
        {"rattlen64_bits": "../crates/bits", "rattlen64_rsp": "../crates/rsp"},
    )
    fpu_pkg = make_rattle_pkg(
        "rattle_fpu_fuzz",
        "rattle_fpu_fuzz.rt",
        ["rattlen64_bits"],
        {"rattlen64_bits": "../crates/bits"},
    )
    cpu_pkg = make_rattle_pkg(
        "rattle_cpu_fuzz",
        "rattle_cpu_fuzz.rt",
        ["rattlen64_bits", "rattlen64_bus", "rattlen64_vr4300"],
        {
            "rattlen64_bits": "../crates/bits",
            "rattlen64_bus": "../crates/bus",
            "rattlen64_vr4300": "../crates/vr4300",
        },
    )

    env = os.environ.copy()
    rattle_dir = os.environ.get("MARACA_RATTLE_DIR", "/opt/rattle")
    env["PATH"] = f"{rattle_dir}:/usr/local/bin:/usr/bin:/bin:" + env.get("PATH", "")
    env["MARACA_RATTLE_DIR"] = rattle_dir

    def build_rattle_pkg(pkg_dir: str, name: str) -> str:
        run_cmd(["cargo-rattle", "build", "--release", "-q"], cwd=pkg_dir, env=env)
        cand = os.path.join(pkg_dir, "target", "release", name)
        if not os.path.exists(cand):
            cand = os.path.join(pkg_dir, "target", "debug", name)
        return cand

    def build_rsp_oracle() -> str:
        out = os.path.join(build_dir, "rsp_oracle")
        run_cmd([
            "g++", "-std=c++14", "-O2", "-msse4.1",
            "-Wno-unused-parameter", "-Wno-missing-field-initializers", "-Wno-empty-body",
            f"-I{parallel_rsp_dir}",
            f"-I{parallel_rsp_dir}/arch/simd/rsp",
            os.path.join(SCRIPT_DIR, "rsp_oracle.cpp"),
            os.path.join(parallel_rsp_dir, "rsp", "vfunctions.cpp"),
            os.path.join(parallel_rsp_dir, "rsp", "reciprocal.cpp"),
            os.path.join(parallel_rsp_dir, "arch", "simd", "rsp", "rsp_core.cpp"),
            "-o", out,
        ])
        return out

    def build_fpu_oracle() -> str:
        out = os.path.join(build_dir, "fpu_oracle")
        run_cmd([
            "gcc", "-O0", "-frounding-math", "-fno-builtin", "-mfpmath=sse", "-msse2",
            os.path.join(SCRIPT_DIR, "fpu_oracle.c"),
            "-lm", "-o", out,
        ])
        return out

    def build_cpu_oracle() -> str:
        out = os.path.join(build_dir, "cpu_oracle")
        run_cmd([
            "gcc", "-O2",
            os.path.join(SCRIPT_DIR, "cpu_oracle.c"),
            "-o", out,
        ])
        return out

    t0 = time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        f_rr = ex.submit(build_rattle_pkg, rsp_pkg, "rattle_rsp_fuzz")
        f_rf = ex.submit(build_rattle_pkg, fpu_pkg, "rattle_fpu_fuzz")
        f_rc = ex.submit(build_rattle_pkg, cpu_pkg, "rattle_cpu_fuzz")
        f_or = ex.submit(build_rsp_oracle)
        f_of = ex.submit(build_fpu_oracle)
        f_oc = ex.submit(build_cpu_oracle)
        bins = {
            "rattle_rsp": f_rr.result(),
            "rattle_fpu": f_rf.result(),
            "rattle_cpu": f_rc.result(),
            "oracle_rsp": f_or.result(),
            "oracle_fpu": f_of.result(),
            "oracle_cpu": f_oc.result(),
        }
    print(f"[build] Compiled all 6 binaries in isolated {build_dir} in {time.monotonic() - t0:.2f}s", flush=True)
    return bins


def _run_shard(args):
    """Worker function: runs both rattle_bin and oracle_bin on a shard of vectors and compares bit-for-bit."""
    track, shard_idx, rattle_bin, oracle_bin, vectors, tags = args
    if len(vectors) != len(tags):
        raise ValueError("missing opcode tags for shard")
    payload = "\n".join(vectors) + "\n"
    r_proc = subprocess.run([rattle_bin], input=payload, text=True, capture_output=True)
    if r_proc.returncode != 0:
        raise RuntimeError(f"[{track} shard {shard_idx}] rattle crashed rc={r_proc.returncode}: {r_proc.stderr[:400]}")
    o_proc = subprocess.run([oracle_bin], input=payload, text=True, capture_output=True)
    if o_proc.returncode != 0:
        raise RuntimeError(f"[{track} shard {shard_idx}] oracle crashed rc={o_proc.returncode}: {o_proc.stderr[:400]}")

    r_lines = r_proc.stdout.splitlines()
    o_lines = o_proc.stdout.splitlines()
    if len(r_lines) != len(vectors) or len(o_lines) != len(vectors):
        raise RuntimeError(
            f"[{track} shard {shard_idx}] line count mismatch: vecs={len(vectors)} rattle={len(r_lines)} oracle={len(o_lines)}"
        )

    per_op_pass = defaultdict(int)
    per_op_fail = defaultdict(int)
    mismatches = []

    for vec, tag, got, exp in zip(vectors, tags, r_lines, o_lines):
        if not got.strip() or not exp.strip():
            raise RuntimeError(f"[{track} shard {shard_idx}] empty output for {tag}")
        if got == exp:
            per_op_pass[tag] += 1
        else:
            per_op_fail[tag] += 1
            # Retain examples for late opcodes even when an earlier opcode
            # has hundreds of failures. The final report uses five per tag.
            if per_op_fail[tag] <= 5:
                mismatches.append((tag, vec, exp, got))

    return dict(per_op_pass), dict(per_op_fail), mismatches


def execute_parallel_track(track: str, rattle_bin: str, oracle_bin: str, vectors: list, tags: list, workers: int):
    t0 = time.monotonic()
    n = len(vectors)
    if not n or len(tags) != n or workers < 1:
        raise ValueError("need nonempty vectors, one opcode tag per vector and positive workers")
    num_shards = min(workers, max(1, n // 256))
    chunk = (n + num_shards - 1) // num_shards
    jobs = []
    for s in range(num_shards):
        lo = s * chunk
        hi = min(n, lo + chunk)
        if lo < hi:
            jobs.append((track, s, rattle_bin, oracle_bin, vectors[lo:hi], tags[lo:hi]))

    per_op_pass = defaultdict(int)
    per_op_fail = defaultdict(int)
    all_mismatches = []

    with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as ex:
        for p_map, f_map, m_list in ex.map(_run_shard, jobs):
            for k, v in p_map.items():
                per_op_pass[k] += v
            for k, v in f_map.items():
                per_op_fail[k] += v
            all_mismatches.extend(m_list)

    elapsed = time.monotonic() - t0
    total_pass = sum(per_op_pass.values())
    total_fail = sum(per_op_fail.values())
    if total_pass + total_fail != n:
        raise RuntimeError(f"[{track}] shard totals do not cover all vectors")
    return {
        "track": track,
        "vectors_tested": n,
        "passed": total_pass,
        "mismatches": total_fail,
        "pass_rate": total_pass / n if n else 1.0,
        "elapsed_sec": round(elapsed, 3),
        "vectors_per_sec": round(n / elapsed, 1) if elapsed > 0 else 0.0,
        "per_opcode": {
            op: {
                "tested": per_op_pass[op] + per_op_fail[op],
                "passed": per_op_pass[op],
                "mismatches": per_op_fail[op],
            }
            for op in sorted(set(per_op_pass.keys()) | set(per_op_fail.keys()))
        },
        "raw_mismatches": all_mismatches,
    }


# ---------------------------------------------------------------------------
# Track 1 Vector Generator: RSP Vector Unit (all 64 function codes)
# ---------------------------------------------------------------------------
def generate_rsp_vectors(seed: int = 0x52535001, per_op: int = 3000):
    rng = random.Random(seed)
    edge_lanes = [0x0000, 0x0001, 0x0002, 0x3FFF, 0x4000, 0x7FFE, 0x7FFF, 0x8000, 0x8001, 0xC000, 0xFFFE, 0xFFFF]
    edge_accs = [
        (0x0000, 0x0000, 0x0000),
        (0x0000, 0x0000, 0x0001),
        (0x0000, 0x7FFF, 0xFFFF),
        (0x0000, 0x8000, 0x0000),
        (0x0001, 0x0000, 0x0000),
        (0x7FFF, 0xFFFF, 0xFFFF),
        (0x8000, 0x0000, 0x0000),
        (0xFFFE, 0xFFFF, 0xFFFF),
        (0xFFFF, 0x7FFF, 0xFFFF),
        (0xFFFF, 0x8000, 0x0000),
        (0xFFFF, 0xFFFF, 0xFFFF),
    ]
    edge_flags = [0x0000, 0x00FF, 0xFF00, 0xFFFF, 0x5555, 0xAAAA, 0x0001, 0x0100, 0x0101, 0x8080]

    def mk_vec(mode: int):
        if mode == 0:
            return [rng.choice(edge_lanes) for _ in range(8)]
        elif mode == 1:
            v = rng.choice(edge_lanes)
            return [v] * 8
        elif mode == 2:
            return [rng.choice(edge_lanes) if (i & 1) == 0 else rng.getrandbits(16) for i in range(8)]
        else:
            return [rng.getrandbits(16) for _ in range(8)]

    def mk_acc(mode: int):
        if mode == 0:
            lanes = [rng.choice(edge_accs) for _ in range(8)]
            return [x[0] for x in lanes], [x[1] for x in lanes], [x[2] for x in lanes]
        elif mode == 1:
            return [0] * 8, [0] * 8, [0] * 8
        else:
            return (
                [rng.getrandbits(16) for _ in range(8)],
                [rng.getrandbits(16) for _ in range(8)],
                [rng.getrandbits(16) for _ in range(8)],
            )

    vectors = []
    tags = []
    for funct, name in RSP_OPCODES:
        for idx in range(per_op):
            e = idx & 15
            if funct in RSP_DIV_FUNCTS:
                vd_reg = 11
                vt_reg = 10
                vs_reg = idx & 7  # de = 0..7
            elif funct in (0x02, 0x0A):  # VRNDP / VRNDN use vs & 1
                vd_reg = 3
                vt_reg = 2
                vs_reg = idx & 1
            elif funct == 0x1D:  # VSAR
                vd_reg = 3
                vt_reg = 2
                vs_reg = 1
            else:
                # Include register aliasing on ~10% of vectors
                r_mode = idx % 20
                if r_mode == 17:
                    vd_reg, vs_reg, vt_reg = 1, 1, 2
                elif r_mode == 18:
                    vd_reg, vs_reg, vt_reg = 2, 1, 2
                elif r_mode == 19:
                    vd_reg, vs_reg, vt_reg = 1, 1, 1
                else:
                    vd_reg, vs_reg, vt_reg = 3, 1, 2

            vs_v = mk_vec(idx & 3)
            vt_v = mk_vec((idx >> 2) & 3)
            vd_v = mk_vec((idx >> 4) & 3)
            ahi, amd, alo = mk_acc(idx % 3)

            if (idx % 4) == 0:
                vco = rng.choice(edge_flags)
                vcc = rng.choice(edge_flags)
                vce = rng.choice([0x00, 0x01, 0x55, 0xAA, 0xFF])
            else:
                vco = rng.getrandbits(16)
                vcc = rng.getrandbits(16)
                vce = rng.getrandbits(8)

            if funct in RSP_DIV_FUNCTS and (idx % 3) == 0:
                div_in = rng.choice(edge_lanes)
                div_out = rng.choice(edge_lanes)
            else:
                div_in = rng.getrandbits(16)
                div_out = rng.getrandbits(16)
            dp_flag = idx & 1

            parts = [f"{funct:02x}", f"{e:x}", f"{vd_reg:x}", f"{vs_reg:x}", f"{vt_reg:x}"]
            parts.extend(f"{x:04x}" for x in vs_v)
            parts.extend(f"{x:04x}" for x in vt_v)
            parts.extend(f"{x:04x}" for x in vd_v)
            parts.extend(f"{x:04x}" for x in ahi)
            parts.extend(f"{x:04x}" for x in amd)
            parts.extend(f"{x:04x}" for x in alo)
            parts.extend([f"{vco:04x}", f"{vcc:04x}", f"{vce:02x}", f"{div_in:04x}", f"{div_out:04x}", f"{dp_flag:x}"])
            vectors.append(" ".join(parts))
            tags.append(name)

    # Force signed overflow in both directions and unsigned wrap in the
    # same instruction. Use an aliased destination and distinct accumulator
    # slices so a no-op, a clear and a wrapping sum all give different states.
    vs = "7fff 8000 ffff 8000 fffe ffff 0001 7000"
    vt = "0001 ffff 0001 8000 0003 ffff 8000 f000"
    for funct, name in RSP_UNDOCUMENTED_OPCODES:
        parts = [f"{funct:02x} 0 1 1 2", vs, vt, vs]
        for word in ("a5a5", "5555", "abcd"):
            parts.extend([word] * 8)
        parts.append("aa55 55aa 81 4567 89ab 1")
        vectors.append(" ".join(parts))
        tags.append(name)

    # Exhaustive Cartesian product of (div_in x raw_in) edge corners for dp_flag=1 on VRCPL/VRSQL
    for funct, name in ((0x31, "VRCPL"), (0x35, "VRSQL")):
        for di in edge_lanes:
            for ri in edge_lanes:
                for de in (0, 7):
                    vt_v = [ri] * 8
                    parts = [f"{funct:02x}", f"{de:x}", "b", f"{de:x}", "a"]
                    parts.extend(["0000"] * 8)
                    parts.extend(f"{x:04x}" for x in vt_v)
                    parts.extend(["a5a5"] * 8)
                    parts.extend(["0000"] * 24)
                    parts.extend(["0000", "0000", "00", f"{di:04x}", "1234", "1"])
                    vectors.append(" ".join(parts))
                    tags.append(name)

    return vectors, tags


def decode_rsp_mismatch(tag: str, vec: str, exp: str, got: str):
    t = vec.split()
    et = exp.split()
    gt = got.split()
    fields = [
        ("vd", 0, 8), ("acc_hi", 8, 16), ("acc_md", 16, 24), ("acc_lo", 24, 32),
        ("vco", 32, 33), ("vcc", 33, 34), ("vce", 34, 35),
        ("div_in", 35, 36), ("div_out", 36, 37), ("dp_flag", 37, 38),
    ]
    diff = {}
    for fname, lo, hi in fields:
        if et[lo:hi] != gt[lo:hi]:
            diff[fname] = {
                "expected_parallel_rsp": et[lo:hi] if hi - lo > 1 else et[lo],
                "actual_rattlen64": gt[lo:hi] if hi - lo > 1 else gt[lo],
            }
    return {
        "op": tag,
        "funct": f"0x{t[0]}",
        "e": int(t[1], 16),
        "vd_reg": int(t[2], 16),
        "vs_reg": int(t[3], 16),
        "vt_reg": int(t[4], 16),
        "vs_in": t[5:13],
        "vt_in": t[13:21],
        "vd_in": t[21:29],
        "acc_hi_in": t[29:37],
        "acc_md_in": t[37:45],
        "acc_lo_in": t[45:53],
        "vco_in": t[53],
        "vcc_in": t[54],
        "vce_in": t[55],
        "div_in": t[56],
        "div_out": t[57],
        "dp_flag_in": t[58],
        "diff": diff,
    }


# ---------------------------------------------------------------------------
# Track 2 Vector Generator: VR4300i COP1 f32/f64 Soft-Float (240,000+ vectors)
# ---------------------------------------------------------------------------
def f32_bits(x: float) -> int:
    return struct.unpack(">I", struct.pack(">f", x))[0]


def f64_bits(x: float) -> int:
    return struct.unpack(">Q", struct.pack(">d", x))[0]


def generate_fpu_vectors(seed: int = 0x46505502):
    rng = random.Random(seed)

    # Binade boundaries + subnormals + signed zeros + Inf + SNaN/QNaN + int overflows
    f32_special = [
        # Synthetic negative integers and fractions around powers of two.
        f32_bits(-6144.0), f32_bits(-6144.0) - 1, f32_bits(-6144.0) + 1,
        f32_bits(-6143.0), f32_bits(-4096.0), f32_bits(-4096.0) - 1, f32_bits(-4096.0) + 1,
        f32_bits(-3073.0), f32_bits(-2048.0), f32_bits(-2048.0) - 1, f32_bits(-2048.0) + 1,
        f32_bits(-1537.75), f32_bits(-32.0), f32_bits(0.25), f32_bits(4.0),
        # Signed zeros & subnormals (1.4e-45f, 1.1754942e-38f, 1.1754944e-38f)
        0x00000000, 0x80000000,
        0x00000001, 0x80000001, 0x00000002, 0x00400000, 0x80400000,
        0x007FFFFE, 0x007FFFFF, 0x807FFFFF,
        0x00800000, 0x80800000, 0x00800001, 0x80800001, 0x01000000,
        # Unit, half-ulp, tie boundaries
        0x3F000000, 0xBF000000, 0x3F7FFFFF, 0x3F800000, 0xBF800000, 0x3F800001,
        0x3FC00000, 0xBFC00000, 0x40000000, 0xC0000000, 0x40200000,
        0x33800000, 0xB3800000, 0x33000000, 0xB3000000, 0x32800000, 0x33800001,
        # INT32 & INT64 conversion boundaries
        0x4B000000, 0x4EFFFFFF, 0xCEFFFFFF, 0x4F000000, 0xCF000000, 0xCF000001,
        0x5EFFFFFF, 0xDEFFFFFF, 0x5F000000, 0xDF000000, 0xDF000001,
        # Overflow boundaries, Inf, SNaN, canonical MIPS QNaN
        0x7F000000, 0xFF000000, 0x7F7FFFFE, 0x7F7FFFFF, 0xFF7FFFFF, 0x5F800000,
        0x7F800000, 0xFF800000,
        0x7FBFFFFF, 0x7FC00000, 0x7F800001, 0xFFBFFFFF, 0xFFFFFFFF,
    ]

    f64_special = [
        f64_bits(-6144.0), f64_bits(-4096.0), f64_bits(-2048.0), f64_bits(-1537.75),
        f64_bits(0.25), f64_bits(4.0),
        0x0000000000000000, 0x8000000000000000,
        0x0000000000000001, 0x8000000000000001,
        0x0008000000000000, 0x8008000000000000,
        0x000FFFFFFFFFFFFE, 0x000FFFFFFFFFFFFF, 0x800FFFFFFFFFFFFF,
        0x0010000000000000, 0x8010000000000000, 0x0010000000000001,
        0x3FE0000000000000, 0xBFE0000000000000,
        0x3FEFFFFFFFFFFFFF, 0x3FF0000000000000, 0xBFF0000000000000, 0x3FF0000000000001,
        0x3FF8000000000000, 0x4000000000000000,
        # Subnormal/normal boundary for CVT.S.D (2^-126, 2^-127, 2^-149, 2^-150)
        f64_bits(2.0 ** -126), f64_bits(2.0 ** -126) - 1, f64_bits(2.0 ** -127),
        f64_bits(2.0 ** -149), f64_bits(2.0 ** -150), f64_bits(-(2.0 ** -126)),
        f64_bits(-(2.0 ** -149)), f64_bits(3.4028234663852886e+38), f64_bits(3.4028235677973366e+38),
        # INT32 & INT64 boundaries
        0x41DFFFFFFFC00000, 0x41DFFFFFFFE00000, 0x41E0000000000000, 0xC1E0000000000000, 0xC1E0000000000001,
        0x433FFFFFFFFFFFFF, 0x4340000000000000, 0x43DFFFFFFFFFFFFF, 0x43E0000000000000,
        0xC3E0000000000000, 0xC3E0000000000001,
        # Max finite, Inf, MIPS QNaN, SNaN
        0x7FEFFFFFFFFFFFFF, 0xFFEFFFFFFFFFFFFF,
        0x7FF0000000000000, 0xFFF0000000000000,
        0x7FF7FFFFFFFFFFFF, 0x7FF8000000000000, 0x7FF0000000000001, 0xFFFFFFFFFFFFFFFF,
    ]

    def rand_f32(kind: int) -> int:
        s = rng.randint(0, 1) << 31
        if kind == 0:
            return rng.getrandbits(32)
        elif kind == 1:  # normal mid-range floats
            e = rng.randint(110, 150)
            return s | (e << 23) | rng.getrandbits(23)
        elif kind == 2:  # subnormal / near-subnormal
            e = rng.choice([0, 0, 1, 2, 126, 127])
            return s | (e << 23) | rng.getrandbits(23)
        elif kind == 3:  # near overflow / special
            e = rng.choice([127, 128, 250, 253, 254, 255])
            return s | (e << 23) | rng.getrandbits(23)
        else:
            return rng.choice(f32_special)

    def rand_f64(kind: int) -> int:
        s = rng.randint(0, 1) << 63
        if kind == 0:
            return rng.getrandbits(64)
        elif kind == 1:
            e = rng.randint(980, 1080)
            return s | (e << 52) | rng.getrandbits(52)
        elif kind == 2:  # subnormal / f32-subnormal boundary
            e = rng.choice([0, 0, 1, 2, 873, 874, 896, 897, 1022, 1023])
            return s | (e << 52) | rng.getrandbits(52)
        elif kind == 3:  # near overflow / f32-overflow boundary
            e = rng.choice([1023, 1054, 1075, 1086, 1150, 1151, 2045, 2046, 2047])
            return s | (e << 52) | rng.getrandbits(52)
        else:
            return rng.choice(f64_special)

    vectors = []
    tags = []

    def emit(op: str, *args):
        vectors.append(" ".join([op] + list(args)))
        tags.append(op)

    # 1. Single-precision binary ops (add_s, sub_s, mul_s, div_s): 4 x 16,000 = 64,000
    for op in ("add_s", "sub_s", "mul_s", "div_s"):
        # Exhaustive edge pairs across all 4 rm x 2 fs
        core_s = f32_special[:16] + [0x00000000, 0x80000000, 0x00000001, 0x80000001, 0x007FFFFF, 0x00800000, 0x7F7FFFFF, 0x7F800000, 0xFF800000, 0x7FBFFFFF, 0x7FC00000]
        for i in range(4000):
            a = core_s[i % len(core_s)]
            b = core_s[(i // len(core_s) + i * 7) % len(core_s)]
            rm = (i >> 0) & 3
            fs = (i >> 2) & 1
            emit(op, f"{a:08x}", f"{b:08x}", str(rm), str(fs))
        for i in range(12000):
            if (i % 5) == 4:
                be = rng.randint(1, 254)
                eb = max(0, min(254, be + rng.randint(-28, 28)))
                a = (rng.randint(0, 1) << 31) | (be << 23) | rng.getrandbits(23)
                b = (rng.randint(0, 1) << 31) | (eb << 23) | rng.getrandbits(23)
            else:
                a = rand_f32(i % 5)
                b = rand_f32((i // 5) % 5)
            emit(op, f"{a:08x}", f"{b:08x}", str(i & 3), str((i >> 2) & 1))

    # 2. Double-precision binary ops (add_d, sub_d, mul_d, div_d): 4 x 16,000 = 64,000
    for op in ("add_d", "sub_d", "mul_d", "div_d"):
        for i in range(4000):
            a = f64_special[i % len(f64_special)]
            b = f64_special[(i * 11 + i // len(f64_special)) % len(f64_special)]
            emit(op, f"{a:016x}", f"{b:016x}", str(i & 3), str((i >> 2) & 1))
        for i in range(12000):
            if (i % 5) == 4:
                be = rng.randint(1, 2046)
                eb = max(0, min(2046, be + rng.randint(-56, 56)))
                a = (rng.randint(0, 1) << 63) | (be << 52) | rng.getrandbits(52)
                b = (rng.randint(0, 1) << 63) | (eb << 52) | rng.getrandbits(52)
            else:
                a = rand_f64(i % 5)
                b = rand_f64((i // 5) % 5)
            emit(op, f"{a:016x}", f"{b:016x}", str(i & 3), str((i >> 2) & 1))

    # 3. SQRT / ABS / NEG (f32 & f64): 24,000
    for a in f32_special:
        emit("abs_s", f"{a:08x}")
        emit("neg_s", f"{a:08x}")
        for rm in range(4):
            for fs in (0, 1):
                emit("sqrt_s", f"{a:08x}", str(rm), str(fs))
    for i in range(7000):
        a = rand_f32(i % 4)
        emit("sqrt_s", f"{a:08x}", str(i & 3), str((i >> 2) & 1))
        if i < 2000:
            emit("abs_s", f"{a:08x}")
            emit("neg_s", f"{a:08x}")

    for a in f64_special:
        emit("abs_d", f"{a:016x}")
        emit("neg_d", f"{a:016x}")
        for rm in range(4):
            for fs in (0, 1):
                emit("sqrt_d", f"{a:016x}", str(rm), str(fs))
    for i in range(7000):
        a = rand_f64(i % 4)
        emit("sqrt_d", f"{a:016x}", str(i & 3), str((i >> 2) & 1))
        if i < 2000:
            emit("abs_d", f"{a:016x}")
            emit("neg_d", f"{a:016x}")

    # 4. CVT.S.D & CVT.D.S: 16,000
    for a in f64_special:
        for rm in range(4):
            for fs in (0, 1):
                emit("cvt_s_d", f"{a:016x}", str(rm), str(fs))
    for i in range(10000):
        a = rand_f64(i % 4)
        emit("cvt_s_d", f"{a:016x}", str(i & 3), str((i >> 2) & 1))
    for a in f32_special:
        emit("cvt_d_s", f"{a:08x}")
    for i in range(5500):
        emit("cvt_d_s", f"{rand_f32(i % 4):08x}")

    # 5. Float -> Int32/Int64 conversions (CVT/TRUNC/ROUND/CEIL/FLOOR x W/L x S/D): 48,000+
    for a in f32_special:
        for rm in range(4):
            emit("cvt_w_s", f"{a:08x}", str(rm))
            emit("cvt_l_s", f"{a:08x}", str(rm))
        for op in ("trunc_w_s", "round_w_s", "ceil_w_s", "floor_w_s", "trunc_l_s", "round_l_s", "ceil_l_s", "floor_l_s"):
            emit(op, f"{a:08x}")
    for i in range(6000):
        s = rng.randint(0, 1) << 31
        e = rng.choice([0, 1, 125, 126, 127, 128, 129, 138, 149, 150, 157, 158, 159, 180, 189, 190, 191, 254, 255])
        frac = rng.choice([0, 1, 0x3FFFFF, 0x400000, 0x400001, 0x7FFFFF, rng.getrandbits(23)])
        x = s | (e << 23) | frac
        emit("cvt_w_s", f"{x:08x}", str(i & 3))
        emit("cvt_l_s", f"{x:08x}", str(i & 3))
        emit(["trunc_w_s", "round_w_s", "ceil_w_s", "floor_w_s"][i & 3], f"{x:08x}")
        emit(["trunc_l_s", "round_l_s", "ceil_l_s", "floor_l_s"][i & 3], f"{x:08x}")

    for a in f64_special:
        for rm in range(4):
            emit("cvt_w_d", f"{a:016x}", str(rm))
            emit("cvt_l_d", f"{a:016x}", str(rm))
        for op in ("trunc_w_d", "round_w_d", "ceil_w_d", "floor_w_d", "trunc_l_d", "round_l_d", "ceil_l_d", "floor_l_d"):
            emit(op, f"{a:016x}")
    for i in range(6000):
        s = rng.randint(0, 1) << 63
        e = rng.choice([0, 1, 1021, 1022, 1023, 1024, 1034, 1053, 1054, 1055, 1075, 1076, 1085, 1086, 1087, 2046, 2047])
        frac = rng.choice([0, 1, (1 << 51) - 1, 1 << 51, (1 << 51) + 1, (1 << 52) - 1, rng.getrandbits(52)])
        x = s | (e << 52) | frac
        emit("cvt_w_d", f"{x:016x}", str(i & 3))
        emit("cvt_l_d", f"{x:016x}", str(i & 3))
        emit(["trunc_w_d", "round_w_d", "ceil_w_d", "floor_w_d"][i & 3], f"{x:016x}")
        emit(["trunc_l_d", "round_l_d", "ceil_l_d", "floor_l_d"][i & 3], f"{x:016x}")

    # 6. Int -> Float conversions (CVT.S.W, CVT.D.W, CVT.S.L, CVT.D.L): 16,000
    crit_i32 = [0, 1, -1, -6144, -6143, -3073, -1537, (1 << 24) - 1, 1 << 24, (1 << 24) + 1, 0x7FFFFFFF, -0x80000000]
    crit_i64 = [
        0, 1, -1, (1 << 52) - 1, 1 << 52, (1 << 53) - 1, 1 << 53, (1 << 53) + 1,
        (1 << 55) - 1, 1 << 55, -(1 << 55), 0x7FFFFFFFFFFFFFFF, -0x8000000000000000,
        0x7FFFFFFFFFFFFC00, 0x7FFFFFFFFFFFF800,
    ]
    for v in crit_i32:
        u = v & 0xFFFFFFFF
        emit("cvt_d_w", f"{u:08x}")
        for rm in range(4):
            emit("cvt_s_w", f"{u:08x}", str(rm))
    for i in range(4000):
        u = rng.getrandbits(32)
        emit("cvt_s_w", f"{u:08x}", str(i & 3))
        emit("cvt_d_w", f"{u:08x}")
    for v in crit_i64:
        u = v & 0xFFFFFFFFFFFFFFFF
        for rm in range(4):
            emit("cvt_s_l", f"{u:016x}", str(rm))
            emit("cvt_d_l", f"{u:016x}", str(rm))
    for i in range(4000):
        u = rng.getrandbits(64)
        emit("cvt_s_l", f"{u:016x}", str(i & 3))
        emit("cvt_d_l", f"{u:016x}", str(i & 3))

    # 7. Comparisons C.cond.S & C.cond.D across all 16 conds: 16,000
    for i in range(8000):
        a = f32_special[i % len(f32_special)] if i < 2000 else rand_f32(i % 5)
        b = f32_special[(i * 7) % len(f32_special)] if i < 2000 else rand_f32((i // 3) % 5)
        emit("cmp_s", f"{a:08x}", f"{b:08x}", str(i & 15))
    for i in range(8000):
        a = f64_special[i % len(f64_special)] if i < 2000 else rand_f64(i % 5)
        b = f64_special[(i * 7) % len(f64_special)] if i < 2000 else rand_f64((i // 3) % 5)
        emit("cmp_d", f"{a:016x}", f"{b:016x}", str(i & 15))

    return vectors, tags


# ---------------------------------------------------------------------------
# Track 3 Vector Generator: VR4300i CPU Unaligned L/S + 64-bit ALU/Shift/Mul/Div
# ---------------------------------------------------------------------------
def generate_cpu_vectors(seed: int = 0x43505503):
    rng = random.Random(seed)
    edge64 = [
        0x0000000000000000, 0x0000000000000001, 0x000000007FFFFFFF, 0x0000000080000000,
        0x00000000FFFFFFFF, 0x0000000100000000, 0x7FFFFFFFFFFFFFFF, 0x8000000000000000,
        0x8000000000000001, 0xFFFFFFFF00000000, 0xFFFFFFFF7FFFFFFF, 0xFFFFFFFF80000000,
        0xFFFFFFFFFFFFFFFE, 0xFFFFFFFFFFFFFFFF, 0x123456789ABCDEF0, 0xFEDCBA9876543210,
    ]
    edge16 = [0x0000, 0x0001, 0x0002, 0x7FFE, 0x7FFF, 0x8000, 0x8001, 0xFFFE, 0xFFFF]

    def r64(idx: int) -> int:
        if (idx % 4) == 0:
            return rng.choice(edge64)
        return rng.getrandbits(64)

    vectors = []
    tags = []

    def emit(op: str, *args):
        vectors.append(" ".join([op] + list(args)))
        tags.append(op)

    # 1. Unaligned Loads (LWL, LWR, LDL, LDR): 4 x 6,000 = 24,000
    for op in ("lwl", "lwr", "ldl", "ldr"):
        for i in range(6000):
            align = i & 7
            mem0 = rng.getrandbits(64)
            mem1 = rng.getrandbits(64)
            rt_init = r64(i)
            rt_reg = 0 if (i % 50) == 0 else 5
            emit(op, str(align), f"{mem0:016x}", f"{mem1:016x}", f"{rt_init:016x}", str(rt_reg))

    # 2. Unaligned Stores (SWL, SWR, SDL, SDR): 4 x 6,000 = 24,000
    for op in ("swl", "swr", "sdl", "sdr"):
        for i in range(6000):
            align = i & 7
            mem0 = rng.getrandbits(64)
            mem1 = rng.getrandbits(64)
            val = r64(i)
            emit(op, str(align), f"{mem0:016x}", f"{mem1:016x}", f"{val:016x}")

    # 3. 64-bit Immediate & Register ALU (DADDIU, DADDI, DADD, DADDU, DSUB, DSUBU): 6 x 4,000 = 24,000
    for op in ("daddiu", "daddi"):
        for i in range(4000):
            rs = r64(i)
            imm = rng.choice(edge16) if (i % 3) == 0 else rng.getrandbits(16)
            rt_init = rng.getrandbits(64)
            emit(op, f"{rs:016x}", f"{imm:04x}", f"{rt_init:016x}")
    for op in ("dadd", "daddu", "dsub", "dsubu"):
        for i in range(4000):
            rs = r64(i)
            rt = r64(i + 1)
            rd_init = rng.getrandbits(64)
            emit(op, f"{rs:016x}", f"{rt:016x}", f"{rd_init:016x}")

    # 4. Shifts (DSLL, DSRL, DSRA, DSLL32, DSRL32, DSRA32, SLL, SRL, SRA, DSLLV, DSRLV, DSRAV, SLLV, SRLV, SRAV): 15 x 2,500 = 37,500
    for op in ("dsll", "dsrl", "dsra", "dsll32", "dsrl32", "dsra32", "sll", "srl", "sra"):
        for i in range(2500):
            emit(op, f"{r64(i):016x}", str(i & 31))
    for op in ("dsllv", "dsrlv", "dsrav", "sllv", "srlv", "srav"):
        for i in range(2500):
            rs = i if i < 128 else rng.getrandbits(64)
            emit(op, f"{rs:016x}", f"{r64(i):016x}")

    # 5. Mul/Div (DMULT, DMULTU, DDIV, DDIVU, MULT, MULTU, DIV, DIVU): 8 x 3,000 = 24,000
    for op in ("dmult", "dmultu", "ddiv", "ddivu", "mult", "multu", "div", "divu"):
        for i in range(3000):
            if i < len(edge64) * len(edge64):
                rs = edge64[i // len(edge64)]
                rt = edge64[i % len(edge64)]
            else:
                rs = r64(i)
                rt = r64(i + 1)
            emit(op, f"{rs:016x}", f"{rt:016x}")

    return vectors, tags


def main():
    ap = argparse.ArgumentParser(description="High-throughput parallel differential fuzzer for rattlen64")
    ap.add_argument("--workers", type=int, default=min(16, os.cpu_count() or 4))
    ap.add_argument("--crates-dir", default=os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", "crates")), help="Read-only path to crates/ directory")
    ap.add_argument("--parallel-rsp-dir", default=os.environ.get("PARALLEL_RSP_DIR", "refs/parallel-rsp"))
    ap.add_argument("--build-dir", default=f"/tmp/diff_fuzz_build_{os.getpid()}")
    ap.add_argument("--report", default=os.path.join(SCRIPT_DIR, "diff_fuzz_report.json"))
    ap.add_argument("--rsp-per-op", type=int, default=3000)
    ap.add_argument("--seed-xor", type=lambda n: int(n, 0), default=0,
                    help="XOR a 32-bit integer into each track seed (default preserves the original streams)")
    ap.add_argument("--keep-build", action="store_true")
    args = ap.parse_args()

    if not 0 <= args.seed_xor <= 0xFFFFFFFF or min(args.workers, args.rsp_per_op) < 1:
        ap.error("need a 32-bit unsigned seed mask, positive workers and positive vectors per op")
    seeds = {"rsp_vu": 0x52535001 ^ args.seed_xor, "cop1_fpu": 0x46505502 ^ args.seed_xor,
             "vr4300_cpu": 0x43505503 ^ args.seed_xor}
    # Only remove the private directory we successfully created ourselves.
    try:
        os.makedirs(args.build_dir, exist_ok=False)
    except FileExistsError:
        ap.error("--build-dir must point to a new directory")
    t_start = time.monotonic()
    try:
        bins = setup_isolated_build(args.build_dir, args.crates_dir, args.parallel_rsp_dir)

        print(f"[track1] Generating RSP VU vectors ({len(RSP_OPCODES)} opcodes x {args.rsp_per_op})...", flush=True)
        rsp_vecs, rsp_tags = generate_rsp_vectors(seed=seeds["rsp_vu"], per_op=args.rsp_per_op)
        t1 = execute_parallel_track("rsp_vu", bins["rattle_rsp"], bins["oracle_rsp"], rsp_vecs, rsp_tags, args.workers)
        # Format minimal reproducers per failing opcode
        t1_repros = defaultdict(list)
        for tag, vec, exp, got in t1.pop("raw_mismatches"):
            if len(t1_repros[tag]) < 5:
                t1_repros[tag].append(decode_rsp_mismatch(tag, vec, exp, got))
        t1["minimal_reproducers"] = dict(t1_repros)
        print(
            f"[track1] RSP VU: {t1['passed']}/{t1['vectors_tested']} passed "
            f"({t1['mismatches']} mismatches) in {t1['elapsed_sec']}s ({t1['vectors_per_sec']} vec/s)",
            flush=True,
        )

        print("[track2] Generating VR4300i COP1 f32/f64 soft-float vectors...", flush=True)
        fpu_vecs, fpu_tags = generate_fpu_vectors(seed=seeds["cop1_fpu"])
        t2 = execute_parallel_track("cop1_fpu", bins["rattle_fpu"], bins["oracle_fpu"], fpu_vecs, fpu_tags, args.workers)
        t2_repros = defaultdict(list)
        for tag, vec, exp, got in t2.pop("raw_mismatches"):
            if len(t2_repros[tag]) < 5:
                t2_repros[tag].append({"op": tag, "input": vec, "expected_c_fenv": exp, "actual_rattlen64": got})
        t2["minimal_reproducers"] = dict(t2_repros)
        print(
            f"[track2] COP1 FPU: {t2['passed']}/{t2['vectors_tested']} passed "
            f"({t2['mismatches']} mismatches) in {t2['elapsed_sec']}s ({t2['vectors_per_sec']} vec/s)",
            flush=True,
        )

        print("[track3] Generating VR4300i CPU unaligned L/S + 64-bit ALU/shift/mul/div vectors...", flush=True)
        cpu_vecs, cpu_tags = generate_cpu_vectors(seed=seeds["vr4300_cpu"])
        t3 = execute_parallel_track("vr4300_cpu", bins["rattle_cpu"], bins["oracle_cpu"], cpu_vecs, cpu_tags, args.workers)
        t3_repros = defaultdict(list)
        for tag, vec, exp, got in t3.pop("raw_mismatches"):
            if len(t3_repros[tag]) < 5:
                t3_repros[tag].append({"op": tag, "input": vec, "expected_ares_c": exp, "actual_rattlen64": got})
        t3["minimal_reproducers"] = dict(t3_repros)
        print(
            f"[track3] VR4300 CPU: {t3['passed']}/{t3['vectors_tested']} passed "
            f"({t3['mismatches']} mismatches) in {t3['elapsed_sec']}s ({t3['vectors_per_sec']} vec/s)",
            flush=True,
        )

        total_vec = t1["vectors_tested"] + t2["vectors_tested"] + t3["vectors_tested"]
        total_mis = t1["mismatches"] + t2["mismatches"] + t3["mismatches"]
        report = {
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "workers": args.workers,
            "seed_xor": args.seed_xor,
            "seeds": seeds,
            "rsp_per_op": args.rsp_per_op,
            "total_vectors_tested": total_vec,
            "total_passed": total_vec - total_mis,
            "total_mismatches": total_mis,
            "total_elapsed_sec": round(time.monotonic() - t_start, 3),
            "tracks": {
                "rsp_vu": t1,
                "cop1_fpu": t2,
                "vr4300_cpu": t3,
            },
        }
        os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)
        with open(args.report, "w") as f:
            json.dump(report, f, indent=2)
        print(f"[report] Wrote {args.report} (total={total_vec}, mismatches={total_mis})", flush=True)
        if total_mis:
            raise SystemExit(1)
    finally:
        if not args.keep_build and os.path.exists(args.build_dir):
            shutil.rmtree(args.build_dir, ignore_errors=True)
            print(f"[cleanup] Removed {args.build_dir}", flush=True)


if __name__ == "__main__":
    main()
