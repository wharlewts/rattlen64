#!/usr/bin/env python3
"""Build and replay individually isolated diagnostics from pinned Libdragon."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tarfile

REVISION = "494f1f586d3d6d5fc65b516a8ce29ccf42f85e15"
CACHE_REVISION = "1b4bb921c852cdcedd947973308b47f1249f4cb7"
CACHE_SHA256 = "f14a9db2438e1bf506544ad2b9ad7ae8ea8ef759f3706d11c65539673938991c"
CASES = (
    "test_exception", "test_exception_syscall", "test_ticks", "test_timer_oneshot",
    "test_irq_reentrancy", "test_dfs_read", "test_eepromfs", "test_cache_invalidate",
    "test_dma_read_misalign", "test_cop1_denormalized_float", "test_rspq_queue_single",
    "test_rspq_load_overlay", "test_rspq_wait_sync_in_block",
    "test_rdpq_clear", "test_rdpq_syncfull_cb", "test_rdpq_triangle",
)
RESULT = re.compile(r"^RATTLE_LIBDRAGON_RESULT (test_\w+) ([012])$", re.M)
EXIT = re.compile(r"^NEMU64_DONE reason=(\w+) steps=(\d+)\b.*$", re.M)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Libdragon adapter anchor changed: {old!r}")
    return source.replace(old, new, 1)


def adapt(source):
    code = replace_once(
        source, "int main() {",
        '#include "rattlen64_case.h"\n'
        'static void rattlen64_result(const char *name, int result) {\n'
        '\tdebugf("RATTLE_LIBDRAGON_RESULT %s %d\\n", name, result);\n'
        '\t__asm__ volatile (".word 0x4200006c" ::: "memory");\n'
        '}\n\nint main() {',
    )
    code = replace_once(
        code, "for (int i=0; i < NUM_TESTS; i++) {",
        "for (int i=0; i < NUM_TESTS; i++) {\n"
        "\t\tif (strcmp(tests[i].name, RATTLE_LIBDRAGON_CASE)) continue;",
    )
    code = replace_once(
        code, '\t\t\tdebugf("SKIP\\n");\t\t\t\n\t\t\tcontinue;',
        "\t\t\trattlen64_result(tests[i].name, TEST_SKIPPED);\n\t\t\treturn 0;",
    )
    return replace_once(
        code, '\t\t\tsuccesses++;\n\t\t\tprintf("PASS\\n");\n\t\t}\n\t}',
        '\t\t\tsuccesses++;\n\t\t\tprintf("PASS\\n");\n\t\t}\n'
        '\t\trattlen64_result(tests[i].name, ctx.result);\n\t\treturn 0;\n\t}',
    )


def parse_result(text, expected, returncode=0):
    results = RESULT.findall(text)
    exits = EXIT.findall(text)
    if returncode or "NEMU64_ERROR" in text or "Exception storm detected" in text:
        status = "error"
    elif (len(results) == 1 and results[0][0] == expected
          and len(exits) == 1 and exits[0][0] == "emux_exit"
          and text.find("RATTLE_LIBDRAGON_RESULT ") < text.find("NEMU64_DONE ")):
        status = {"0": "pass", "1": "fail", "2": "skip"}[results[0][1]]
    elif not results and len(exits) == 1 and exits[0][0] == "budget":
        status = "incomplete"
    else:
        status = "error"
    return {"status": status, "steps": int(exits[0][1]) if len(exits) == 1 else None}


def build(source, sdk, output, selected, all_cases=False, updated_cache=None):
    output.mkdir(parents=True, exist_ok=False)
    stage = output / "sdk-source"
    stage.mkdir()
    archive = subprocess.check_output([
        "git", "-C", str(source), "archive", REVISION, "tests", "src", "LICENSE.md",
    ])
    with tarfile.open(fileobj=io.BytesIO(archive)) as tree:
        tree.extractall(stage, filter="data")
    tests = stage / "tests"
    testrom = tests / "testrom.c"
    original = testrom.read_text()
    available = re.findall(r"^\s*TEST_FUNC\((test_\w+),", original, re.M)
    if all_cases:
        selected = available
    unknown = set(selected) - set(available)
    if unknown:
        raise ValueError(f"Not registered in pinned Libdragon: {sorted(unknown)}")
    if updated_cache:
        raw_cache = updated_cache.read_bytes()
        if sha256(raw_cache) != CACHE_SHA256:
            raise ValueError("Replacement cache test does not match pinned Realitydevkit source")
        # The pinned Libdragon API returns uint32_t before the pi_addr_t typedef.
        (tests / "test_cache.c").write_text(
            replace_once(raw_cache.decode(), 'pi_addr_t rom = dfs_rom_addr(', 'uint32_t rom = dfs_rom_addr(')
        )
    testrom.write_text(adapt(original))
    roms = {}
    for case in selected:
        (tests / "rattlen64_case.h").write_text(f'#define RATTLE_LIBDRAGON_CASE "{case}"\n')
        with (output / "build.log").open("ab") as log:
            subprocess.run(["make", "-j4", f"N64_INST={sdk}", "-C", str(tests), "testrom_emu.z64"],
                           stdout=log, stderr=subprocess.STDOUT, check=True)
        data = (tests / "testrom_emu.z64").read_bytes()
        (output / f"{case}.z64").write_bytes(data)
        roms[case] = sha256(data)
    gcc = subprocess.check_output([str(sdk / "bin/mips64-elf-gcc"), "--version"], text=True).splitlines()[0]
    library = sdk / "mips64-elf/lib/libdragon.a"
    manifest = {"source_revision": REVISION, "compiler": gcc,
                "library_sha256": sha256(library.read_bytes()), "rom_sha256": roms}
    if updated_cache:
        manifest["cache_test_override"] = {"source_revision": CACHE_REVISION, "source_sha256": CACHE_SHA256}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


def run(rom_dir, runner, output, steps, jobs, timeout):
    manifest = json.loads((rom_dir / "manifest.json").read_text())
    if manifest.get("source_revision") != REVISION or not manifest.get("rom_sha256"):
        raise ValueError("Expected a nonempty pinned Libdragon manifest")
    output.mkdir(parents=True, exist_ok=False)

    def replay(case, expected_hash, mode):
        rom = rom_dir / f"{case}.z64"
        if sha256(rom.read_bytes()) != expected_hash:
            raise ValueError(f"ROM hash mismatch for {case}")
        argv = [str(runner), str(rom), str(steps)]
        if mode == "pipeline":
            argv.append("--pipeline")
        try:
            result = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            text = exc.stdout or b""
            parsed = {"status": "timeout", "steps": None}
        else:
            text = result.stdout
            parsed = parse_result(text.decode(errors="replace"), case, result.returncode)
            if (b"RATTLEN64_PIPELINE enabled" in text) != (mode == "pipeline"):
                parsed["status"] = "error"
        (output / f"{case}-{mode}.log").write_bytes(text)
        diagnostic = text.decode(errors="replace").splitlines()
        diagnostic = [line for line in diagnostic if not line.startswith(("**** Starting", "RATTLE_", "NEMU64_DONE"))]
        return {"case": case, "mode": mode, **parsed, "log_sha256": sha256(text),
                "diagnostic": diagnostic[-15:] if parsed["status"] != "pass" else []}

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = [pool.submit(replay, case, h, mode) for case, h in manifest["rom_sha256"].items()
                   for mode in ("default", "pipeline")]
        results = [job.result() for job in futures]
    evidence = {"fixture": manifest, "runner_sha256": sha256(runner.read_bytes()), "step_budget": steps,
                "host_timeout_seconds": timeout, "results": results}
    (output / "receipt.json").write_text(json.dumps(evidence, indent=2) + "\n")
    for result in results:
        print(f"{result['case']:<33} {result['mode']:<8}  {result['status']:<10}  {result['steps']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    stage = sub.add_parser("build")
    for flag in ("source", "sdk", "out"):
        stage.add_argument(f"--{flag}", type=Path, required=True)
    selection = stage.add_mutually_exclusive_group()
    selection.add_argument("--case", action="append")
    selection.add_argument("--all", action="store_true")
    stage.add_argument("--updated-cache", type=Path, help="Use the pinned Realitydevkit cache oracle")
    replay = sub.add_parser("run")
    for flag in ("roms", "runner", "out"):
        replay.add_argument(f"--{flag}", type=Path, required=True)
    replay.add_argument("--steps", type=int, default=30_000_000)
    replay.add_argument("--jobs", type=int, default=4)
    replay.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    if args.command == "build":
        build(args.source.resolve(), args.sdk.resolve(), args.out.resolve(),
              tuple(dict.fromkeys(args.case or CASES)), args.all, args.updated_cache)
    else:
        run(args.roms.resolve(), args.runner.resolve(), args.out.resolve(), args.steps, args.jobs, args.timeout)


if __name__ == "__main__":
    main()
