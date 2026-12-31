"""Offline G2 join for the pinned all-quick aggregate and reviewed case inventory."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import zlib

from inventories import unique
from platform_records import DONE, EFFECTIVE_CONTROLLERS, MARKER
from tools.commercial_inputs import CICS
from tools.commercial_sweep import encoded

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/external_suites"))
try:
    import systemtest_matrix as matrix
finally:
    sys.path.pop(0)

NAME = "all-quick"
ORACLE = "n64-systemtest/" + matrix.SOURCE
COMMAND = ["nemu64_runner", "all-quick.z64", str(matrix.IMAGES[NAME][1]), "--pipeline"]
MATRIX_COMMAND = ["python3", "tools/external_suites/systemtest_matrix.py", "--group", "quick",
                  "--roms", "roms", "--out", "matrix",
                  "--runner", "tools/nemu64_runner/target/release/nemu64_runner"]
FILES = ("tools/nemu64_runner/Rattle.json", "tools/nemu64_runner/src/main.rt",
         "tools/external_suites/systemtest_matrix.py", "tools/external_suites/run_external_suites.py")


def provenance(source, binary, review, toolchain, build_log):
    """Freeze the runner build, matrix inputs and independently reviewed inventory."""
    return dict(crates_sha256=source, binary_sha256=binary, review_sha256=review,
                build_log_sha256=build_log, toolchain=toolchain, build_exit=0,
                build_cwd="tools/nemu64_runner", build_argv=["cargo-rattle", "build", "--release"],
                files={file: sha256((ROOT / file).read_bytes()).hexdigest() for file in FILES},
                source=matrix.SOURCE, group="quick", input_sha256=matrix.IMAGES[NAME][3],
                matrix_argv=MATRIX_COMMAND, argv=COMMAND, effective_controllers=EFFECTIVE_CONTROLLERS)


def image_seed(image):
    """Mirror PowerOn::ipl3_8mb_for_rom and detect_cic_seed, including the fallback."""
    if len(image) < 4096:
        raise ValueError("truncated pipeline-test IPL3")
    crc = zlib.crc32(image[0x40:0x1000])
    return CICS.get(crc, (None, 0x3F))[1]


def native(log, registrations, cic_seed):
    # outcome() reads only the summary up to Slowest tests and accepts a partial
    # termination record. Check the complete envelope and both sides of the summary.
    text = log.decode("utf-8")
    verdict = matrix.outcome(NAME, text)
    _, limit, totals, _ = matrix.IMAGES[NAME]
    done = log.splitlines(keepends=True)[-1]
    if (not log.startswith(MARKER) or log.count(b"RATTLEN64_") != 1
            or log.count(b"NEMU64_") != 1 or not DONE.fullmatch(done)
            or not done.startswith(f"NEMU64_DONE reason=emux_exit steps={verdict['steps']} ".encode())
            or type(cic_seed) is not int or cic_seed not in {0x3F, 0x78, 0x91, 0x85}
            or not done.endswith(f" cic_seed=0x{cic_seed:02X}\n".encode())
            or not 0 < verdict["steps"] <= limit or verdict["status"] != "PASS"
            or verdict["failed_lines"] != 0 or any(c["failed"] for c in verdict["counts"].values())):
        raise ValueError("pipeline-test failure or invalid endpoint")
    before, _, after = text.partition("Finished in ")
    runs = [line for line in before.splitlines() if line.startswith("Running ")]
    if (not runs or any(not line[8:].strip() for line in runs) or runs != registrations
            or "Running " in after or "Finished in " in after or text.count("Slowest tests:") > 1
            or "Slowest tests:" in before or re.search(r"[\x00-\x08\x0b-\x1f]", text)):
        raise ValueError("pipeline-test incomplete or inconsistent registration stream")
    summary, _, tail = after.partition("Slowest tests:")
    outside = before + "\n" + tail
    if (re.search(r"\bfail(?:ed|ures?)?\b|success rate", outside, re.I)
            or re.search(r"\b(?:base|timing|cycle|cp0-hazards|poorly-understood-quirk)=0\b",
                         outside, re.I)):
        raise ValueError("pipeline-test contradictory output outside summary")
    # The native parser converts arbitrary digit strings to integers.
    for category, total in totals.items():
        line = rf"{re.escape(category)}:[ \t]+Failed 0 of {total} tests \(100% success rate\)"
        if not re.search(line, summary):
            raise ValueError(f"different pipeline-test summary for {category}")
    return verdict


def replay(load, report, runner, registrations, cic_seed):
    _, limit, _, image = matrix.IMAGES[NAME]
    log = load(report["log_sha256"])
    result = dict(rom_sha256=image, max_steps=limit, **native(log, registrations, cic_seed))
    expected = dict(source=matrix.SOURCE, runner_sha256=runner, pipeline=True, domain="I_boot",
                    reset="cold IPL3", memory_bytes=8 << 20, controllers="none",
                    timing="UNPINNED", results={NAME: result})
    summary = json.loads(load(report["summary_sha256"]), object_pairs_hook=unique)
    if encoded(summary) != encoded(expected):
        raise ValueError("different pipeline-test native summary")


def review_manifest(load, name, source, runner):
    build = json.loads(load(name), object_pairs_hook=unique)
    review = build["review_sha256"]
    log, tool = build["build_log_sha256"], build["toolchain"]
    if (type(tool) is not str or not tool.strip()
            or encoded(build) != encoded(provenance(source, runner, review, tool, log))):
        raise ValueError("different pipeline-test build or protocol")
    load(log)
    manifest = json.loads(load(review), object_pairs_hook=unique)
    reviewer = manifest.get("reviewer") if type(manifest) is dict else None
    if (type(reviewer) is not str or not reviewer.strip()
            or set(manifest) != {"reviewer", "cases", "registrations", "cic_seed"}
            or type(manifest["cic_seed"]) is not int
            or manifest["cic_seed"] != image_seed(load(matrix.IMAGES[NAME][3]))
            or type(manifest["cases"]) is not dict
            or Counter(manifest["cases"].values()) != matrix.IMAGES[NAME][2]):
        raise ValueError("incomplete pipeline-test review or category inventory")
    return manifest


def verify(expected, actual, load, source):
    keys = [k for k in actual if k[:2] == ("G2", "pipeline-test")]
    bindings = {(actual[k]["binary_sha256"], actual[k]["provenance_sha256"],
                 actual[k]["evidence_sha256"]) for k in keys}
    if len(bindings) != 1:
        raise ValueError("inconsistent pipeline-test build or evidence")
    runner, build, evidence = bindings.pop()
    cases = {}
    for key in keys:
        _, _, case, mode, oracle = key
        spec, row = expected[key], actual[key]
        category = spec.get("category")
        if (mode != "pipeline" or oracle != ORACLE or case in cases or category is None
                or spec["argv"] != COMMAND or spec["input_sha256"] != matrix.IMAGES[NAME][3]
                or row.get("category") != category):
            raise ValueError(f"different pipeline-test identity {key}")
        common = {"gate", "suite", "case", "mode", "oracle", "category", "argv",
                  "binary_sha256", "provenance_sha256", "input_sha256"}
        if (spec.keys() != common | {"requirements"}
                or row.keys() != common | {"status", "crates_sha256", "evidence_sha256"}):
            raise ValueError("unexpected pipeline-test measurement")
        cases[case] = category
    review = review_manifest(load, build, source, runner)
    if cases != review["cases"]:
        raise ValueError("different pipeline-test case membership")
    report = json.loads(load(evidence), object_pairs_hook=unique)
    receipt = dict(provenance_sha256=build, exit_code=0, log_sha256=report["log_sha256"],
                   summary_sha256=report["summary_sha256"])
    if encoded(report) != encoded(receipt):
        raise ValueError("different pipeline-test receipt")
    replay(load, report, runner, review["registrations"], review["cic_seed"])
