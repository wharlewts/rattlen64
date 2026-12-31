"""Replay the 30M-step startup subset. Never treat a contrast as C1 evidence."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import tempfile

from stage_order import HERE, stage_order
from cases import CASES, CLASSIFIER, MANIFEST, inputs
from receipt import ROOT, build_hash, digest, require, tree_digest, unique

MODES = {"default": "false 512 1", "half": "false 512 0", "pipeline": "true 2976 1"}


def jobs(paths):
    for mode in MODES:
        for key, (rom, pad) in paths.items():
            yield f"{key}-{mode}", key, mode, rom, pad


def execute(runner, paths, out):
    out.mkdir(mode=0o700)

    def run(job):
        name, _, mode, rom, pad = job
        with (out / f"{name}.log").open("xb") as log:
            subprocess.run([runner, rom, out / f"{name}.raw", mode, pad], stdout=log,
                           check=True, timeout=600)
        require(Path(log.name).read_bytes().endswith(b"DONE\n"), "incomplete run")

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(run, jobs(paths)))


def provenance(runner, build, parent):
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        staged = Path(tmp) / "staged"
        stage_order(staged)
        generated = build_hash(staged)
    require(generated == build_hash(build), "generated source drift")
    files = [p for name in ("startup_order", "list_trace", "boot_trace", "wait_trace")
             for p in sorted((HERE.parent / name).glob("*")) if p.suffix in {".py", ".rt"}]
    return dict(scope="startup only", oracle="software", steps=30000000,
                generated_sha256=generated, crates_sha256=tree_digest(ROOT / "crates"),
                scripts={str(p.relative_to(ROOT)): digest(p) for p in files},
                runner_sha256=digest(runner), manifest_sha256=MANIFEST, classifier_sha256=CLASSIFIER)


def capture(name, mode, out, hashes):
    lines = []
    for ext in ("raw", "log"):
        path = out / f"{name}.{ext}"
        require(digest(path) == hashes[path.name], f"{path.name} changed")
        if ext == "log":
            lines = path.read_text().splitlines()
    require(lines[0] == "BOOT 8388608 1 63 1 " + MODES[mode] and lines[-1] == "DONE",
            "mode or completion mismatch")
    states = [line.split() for line in lines if line.startswith("STATE ")]
    require(len(states) == 3, "checkpoint count")
    return states


def reference(proof, paths):
    require(set(paths) == set(CASES), "missing image or control")
    frozen = json.loads((HERE / "reference.json").read_bytes(), object_pairs_hook=unique)
    require(frozen["generated_sha256"] == proof["generated_sha256"], "observer mismatch")
    expected = {name + "." + ext for name, *_ in jobs(paths) for ext in ("raw", "log")}
    require(set(frozen["hashes"]) == expected, "incomplete reference")
    return frozen


def compare(proof, paths, out):
    from clocks import analyze
    frozen = reference(proof, paths)
    rows = {}
    for name, key, mode, rom, pad in jobs(paths):
        states = capture(name, mode, out, frozen["hashes"])
        rows[name] = dict(rom=digest(rom), pad=digest(pad), states=states,
                          witness=analyze(out / f"{name}.raw", key, mode, states))
    return json.dumps(dict(provenance=proof, rows=rows, reference=frozen), sort_keys=True,
                      indent=2) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("runner", "build", "fleet", "roms", "out"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    runner, out = args.runner.resolve(strict=True), args.out.resolve()
    require(not out.is_relative_to(ROOT), "private traces belong outside the repository")
    proof = provenance(runner, args.build, out.parent)
    paths = inputs(args.fleet, args.roms)
    reference(proof, paths)
    if args.run:
        execute(runner, paths, out)
    result = compare(proof, paths, out)
    require(proof == provenance(runner, args.build, out.parent), "source or runner changed")
    inputs(args.fleet, args.roms)
    receipt = out / "result.json"
    if args.run:
        with receipt.open("x") as stream:
            stream.write(result)
    require(receipt.read_text() == result, "receipt mismatch")
    print("12 startup observations reproduced. No C1 credit.")


if __name__ == "__main__":
    main()
