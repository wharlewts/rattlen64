"""Capture deterministic upstream fill cases and replay them against RattleN64."""

import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tempfile

REVISION = "1cecd042b2619bc505c12bfdc713808386f2b54d"
ANGRYLION_REVISION = "31bdb1f0a79dd726017a38432540c6b5db0fa117"
SUITES = ("fill-8", "fill-16", "fill-16-interlace", "fill-32", "fill-rect")
HERE = Path(__file__).resolve().parent
FIXTURES = HERE / "upstream-fill.json"

EXPORT = '''
inline void export_fill_fixture(RDP::ReplayerState &state)
{
    const char *root = std::getenv("RN_RDP_CAPTURE");
    if (!root)
        throw std::runtime_error("missing RN_RDP_CAPTURE");
    const auto prefix = std::string(root);
    const auto write_be = [](std::ostream &out, uint32_t word) {
        for (int shift = 24; shift >= 0; shift -= 8)
            out.put(char((word >> unsigned(shift)) & 255));
    };
    std::ofstream commands(prefix + ".dpc", std::ios::binary);
    for (uint32_t word : RDP::rn_capture_words)
        write_be(commands, word);
    commands.close();
    auto *rdram = state.reference->get_rdram();
    auto size = state.gpu->get_rdram_size();
    std::vector<char> bytes(size);
    for (size_t i = 0; i < size; i++)
        bytes[i] = char(rdram[i ^ 3]);
    std::ofstream oracle(prefix + ".rdram", std::ios::binary);
    oracle.write(bytes.data(), bytes.size());
    oracle.close();
    if (!commands || !oracle)
        throw std::runtime_error("failed to write RDP capture");
}
'''


def git(checkout, *args):
    return subprocess.check_output(["git", "-C", str(checkout), *args], text=True)


def replace_once(data, source, replacement):
    if data.count(source) != 1:
        raise ValueError(f"unexpected source shape around {source!r}")
    return data.replace(source, replacement, 1)


def prepare(source, output):
    if git(source, "rev-parse", "HEAD").strip() != REVISION:
        raise ValueError("wrong ParaLLEl-RDP revision")
    submodules = git(source, "submodule", "status", "--recursive").splitlines()
    if not submodules or any(not line.startswith(" ") for line in submodules):
        raise ValueError("missing or modified submodule revisions")
    if git(source / "angrylion-rdp-plus", "rev-parse", "HEAD").strip() != ANGRYLION_REVISION:
        raise ValueError("unexpected Angrylion revision")
    # The generated sources use working-tree headers and link the checkout's libraries.
    for checkout in (source, *(source / line.split()[1] for line in submodules)):
        if git(checkout, "status", "--porcelain", "--untracked-files=no").strip():
            raise ValueError(f"tracked upstream files modified: {checkout}")
    header = git(source, "show", "HEAD:conformance_utils.hpp")
    hook = "void Interface::notify_command(Op cmd_id, uint32_t, const uint32_t *words)\n{"
    header = replace_once(header, hook,
                          "static std::vector<uint32_t> rn_capture_words;\n\n"
                          "void Interface::notify_command(Op cmd_id, uint32_t count, const uint32_t *words)\n{\n"
                          "\tif (current_context == 0)\n"
                          "\t\trn_capture_words.insert(rn_capture_words.end(), words, words + count);")
    code = git(source, "show", "HEAD:rdp_conformance.cpp")
    code = replace_once(code, '#include "conformance_utils.hpp"',
                        '#include "capture_utils.hpp"\n#include <cstdlib>\n#include <fstream>\n'
                        '#include <stdexcept>\n' + EXPORT)
    # Export after the upstream comparison has succeeded and before any next frame.
    code = replace_once(code, "\n\t\t\tstate.device->next_frame_context();\n\t\t}\n\t\telse",
                        "\n\t\t\texport_fill_fixture(state);\n"
                        "\t\t\tstate.device->next_frame_context();\n\t\t}\n\t\telse")
    code = replace_once(code, "\n\tstruct Suite\n", "\n\tif (cli_args.lo != cli_args.hi || !(" +
                        " || ".join(f'cli_args.suite == "{name}"' for name in SUITES) +
                        "))\n\t\treturn EXIT_FAILURE;\n\n\tstruct Suite\n")
    output.mkdir(parents=True, exist_ok=True)
    (output / "capture.cpp").write_text(code)
    (output / "capture_utils.hpp").write_text(header)


def capture(exporter, output, iterations):
    output.mkdir(parents=True, exist_ok=True)
    cases = []
    for suite in SUITES:
        for index in range(iterations):
            prefix = output.resolve() / f"{suite}-{index}"
            log = subprocess.run([str(exporter), "--suite", suite, "--range", str(index), str(index)],
                                 env={**os.environ, "RN_RDP_CAPTURE": str(prefix)}, cwd=output,
                                 capture_output=True, timeout=120)
            (output / f"{suite}-{index}.log").write_bytes(log.stdout + log.stderr)
            if log.returncode or b"====== PASSED ======" not in log.stdout + log.stderr:
                raise ValueError(f"{prefix.name}: both upstream references must agree")
            stream = (output / f"{suite}-{index}.dpc").read_bytes()
            raw_oracle = Path(str(prefix) + ".rdram")
            oracle = raw_oracle.read_bytes()
            if len(oracle) != 4 << 20:
                raise ValueError(f"{prefix.name}: unexpected reference size {len(oracle)}")
            if len(stream) == 0 or len(stream) % 8 or len(stream) >= 4096:
                raise ValueError(f"{prefix.name}: invalid command size")
            Path(str(prefix) + ".rdram.gz").write_bytes(gzip.compress(oracle, mtime=0))
            raw_oracle.unlink()
            cases.append(dict(suite=suite, iteration=index, commands=stream.hex(),
                              rdram_sha256=sha256(oracle).hexdigest(), nonzero_bytes=len(oracle) - oracle.count(0)))
    (output / "fixtures.json").write_text(json.dumps(
        dict(revision=REVISION, angrylion_revision=ANGRYLION_REVISION, cases=cases), indent=2) + "\n")


def byte_differences(expected, actual):
    """Count unequal bytes and locate the first one in bounded scratch space."""
    if len(expected) != len(actual):
        raise ValueError("RDRAM lengths differ")
    result = {"different_bytes": 0}
    block = 65536
    for start in range(0, len(expected), block):
        left = expected[start:start + block]
        right = actual[start:start + block]
        if left == right:
            continue
        # XOR preserves byte boundaries. Each zero byte represents one match.
        delta = int.from_bytes(left, "little") ^ int.from_bytes(right, "little")
        mask = delta.to_bytes(len(left), "little")
        result["different_bytes"] += len(mask) - mask.count(0)
        if "first_byte" not in result:
            offset = next(i for i, byte in enumerate(mask) if byte)
            result.update(first_byte=start + offset, expected=left[offset], actual=right[offset])
    return result


def replay(runner, fixture, exports):
    source = json.loads(fixture.read_text())
    if (source["revision"], source["angrylion_revision"]) != (REVISION, ANGRYLION_REVISION):
        raise ValueError("unexpected fixture provenance")
    results = []
    with tempfile.TemporaryDirectory(prefix="rdp-fill-replay-") as folder:
        commands = Path(folder) / "commands.bin"
        actual = Path(folder) / "actual.rdram"
        for case in source["cases"]:
            name = f'{case["suite"]}-{case["iteration"]}'
            commands.write_bytes(bytes.fromhex(case["commands"]))
            actual.unlink(missing_ok=True)
            log = subprocess.run([str(runner), str(commands), str(actual)], capture_output=True, timeout=10)
            if log.returncode or b"RDP_REFERENCE_REPLAY_OK" not in log.stdout:
                raise ValueError(f"{name}: runner error ({log.returncode}): {log.stdout!r} {log.stderr!r}")
            data = actual.read_bytes()
            if len(data) != 4 << 20:
                raise ValueError(f"{name}: unexpected RattleN64 RDRAM size")
            digest = sha256(data).hexdigest()
            passing = digest == case["rdram_sha256"]
            row = dict(case=name, status="pass" if passing else "mismatch", result_sha256=digest)
            if exports and not passing:
                expected = gzip.decompress((exports / f"{name}.rdram.gz").read_bytes())
                if sha256(expected).hexdigest() != case["rdram_sha256"]:
                    raise ValueError(f"{name}: oracle artifact hash mismatch")
                row.update(byte_differences(expected, data))
            results.append(row)
    return dict(runner_sha256=sha256(runner.read_bytes()).hexdigest(),
                fixtures_sha256=sha256(fixture.read_bytes()).hexdigest(),
                totals=dict(Counter(row["status"] for row in results)), results=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    build = sub.add_parser("prepare")
    build.add_argument("source", type=Path)
    build.add_argument("output", type=Path)
    export = sub.add_parser("capture")
    export.add_argument("exporter", type=Path)
    export.add_argument("output", type=Path)
    export.add_argument("--iterations", type=int, choices=range(1, 33), default=4)
    replay_cli = sub.add_parser("replay")
    replay_cli.add_argument("runner", type=Path)
    replay_cli.add_argument("--fixture", type=Path, default=FIXTURES)
    replay_cli.add_argument("--exports", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.source, args.output)
    elif args.action == "capture":
        capture(args.exporter.resolve(), args.output, args.iterations)
    else:
        result = replay(args.runner.resolve(), args.fixture, args.exports)
        print(json.dumps(result, indent=2))
        return int(result["totals"].get("mismatch", 0) != 0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
