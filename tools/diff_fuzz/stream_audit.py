"""Compare every output byte of two retained differential builds on all 64 masks."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv
from hashlib import sha256
from pathlib import Path
import subprocess
from itertools import repeat

from check_masks import SEEDS, inventory
from run_diff_fuzz import generate_cpu_vectors, generate_fpu_vectors, generate_rsp_vectors


TRACKS = (("rsp_vu", "rsp", generate_rsp_vectors),
          ("cop1_fpu", "fpu", generate_fpu_vectors),
          ("vr4300_cpu", "cpu", generate_cpu_vectors))


def output(program, payload):
    run = subprocess.run([program], input=payload, capture_output=True, check=True, timeout=300)
    if run.stderr:
        raise ValueError(f"diagnostics from {program}")
    return run.stdout


def compare(mask, track, vectors, payload, before, after, reference):
    if before != after:
        raise ValueError(f"{mask}/{track} model output changed")
    rows = []
    for index, (vector, actual, expected) in enumerate(zip(
            vectors, before.splitlines(), reference.splitlines(), strict=True)):
        if not actual.strip() or not expected.strip():
            raise ValueError(f"{mask}/{track} blank result at index {index}")
        if actual != expected:
            rows.append((mask, track, index, vector, actual.decode(), expected.decode()))
    summary = (mask, track, len(vectors), len(rows), sha256(payload).hexdigest(),
               sha256(before).hexdigest(), sha256(reference).hexdigest())
    return summary, rows


def run(mask, baseline, candidate):
    results = []
    for track, name, generator in TRACKS:
        vectors, tags = generator(seed=SEEDS[track] ^ mask)
        if len(tags) != len(vectors) or Counter(tags) != inventory()[track]:
            raise ValueError(f"invalid generator counts for {mask}/{track}")
        data = ("\n".join(vectors) + "\n").encode()
        harness = f"rattle_{name}_fuzz/target/release/rattle_{name}_fuzz"
        results.append(compare(mask, track, vectors, data, output(baseline / harness, data),
                               output(candidate / harness, data), output(baseline / (name + "_oracle"), data)))
    return results


def audit(baseline, candidate, out, workers):
    for _, name, _ in TRACKS:
        oracle = name + "_oracle"
        if (baseline / oracle).read_bytes() != (candidate / oracle).read_bytes():
            raise ValueError(f"oracle binaries differ for {name}")
    out.mkdir(parents=True, exist_ok=False)
    disagreements = 0
    with (ProcessPoolExecutor(workers) as pool, (out / "streams.csv").open("x", newline="") as stream,
          (out / "differences.csv").open("x", newline="") as differences):
        summaries = csv.writer(stream, lineterminator="\n")
        examples = csv.writer(differences, lineterminator="\n")
        summaries.writerow(["mask", "track", "vectors", "differences", "input_sha256",
                            "shared_output_sha256", "oracle_sha256"])
        examples.writerow(["mask", "track", "index", "input", "shared_output", "oracle"])
        for batch in pool.map(run, range(64), repeat(baseline), repeat(candidate)):
            for summary, rows in batch:
                summaries.writerow(summary)
                examples.writerows(rows)
                disagreements += len(rows)
    return disagreements


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "candidate", "out"):
        ap.add_argument("--" + name, required=True, type=Path)
    ap.add_argument("--workers", type=int, default=1)
    args = ap.parse_args()
    if args.workers < 1 or args.baseline.resolve() == args.candidate.resolve():
        ap.error("need positive worker count and distinct builds")
    count = audit(args.baseline, args.candidate, args.out, args.workers)
    print(f"64 masks, equal model output streams, {count} oracle differences")
    raise SystemExit(int(count != 0))
