"""Replay the pinned Wave 9 corpus with initial RDRAM and logical TMEM bytes."""

import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile

from upstream_fill import ANGRYLION_REVISION, REVISION, byte_differences

HERE = Path(__file__).resolve().parent
SYNC = bytes.fromhex("2900000000000000")


def logical_tmem(raw):
    # Capture wrote little-endian host words verbatim. RDRAM was already swapped.
    if len(raw) != 4096:
        raise ValueError("expected 4096 texture bytes")
    return bytes(raw[i ^ 3] for i in range(4096))


def run(runner, commands, ram, texture, reject=False, expected_tmem=None, receipt=None):
    with tempfile.TemporaryDirectory(prefix="rdp-seed-") as folder:
        base = Path(folder)
        stream, initial, tex, out = (base / name for name in ("cmd", "ram", "tex", "out"))
        stream.write_bytes(commands)
        initial.write_bytes(ram)
        tex.write_bytes(texture)
        options = ["--report"] if receipt is not None else []
        log = subprocess.run([runner, stream, out, *options, "--init-rdram", initial, "--init-tmem", tex],
                             capture_output=True, timeout=15, check=True)
        tmem = base / "out.tmem"
        if reject:
            if log.stdout.strip() != b"RDP_REFERENCE_REPLAY_ERROR" or out.exists() or tmem.exists():
                raise ValueError("invalid seed accepted")
            return
        lines = log.stdout.splitlines()
        if receipt is not None and len(lines) == 2:
            label, current, end, count = lines.pop(0).split()
            if label != b"DP" or (int(current), int(end), int(count)) != (len(commands), len(commands), 1):
                raise ValueError("incomplete DP submission")
            receipt.update(current=int(current), end=int(end), sync_count=int(count))
        elif receipt is not None:
            raise ValueError("missing DP report")
        if lines != [b"RDP_REFERENCE_REPLAY_OK"]:
            raise ValueError(f"runner failed: {log.stdout!r} {log.stderr!r}")
        actual_tmem = tmem.read_bytes()
        if expected_tmem is None and actual_tmem != texture:
            raise ValueError("unexpected TMEM mutation in load-free stream")
        if expected_tmem is not None and sha256(actual_tmem).hexdigest() != expected_tmem:
            raise ValueError("TMEM digest mismatch")
        actual = out.read_bytes()
        if receipt is not None:
            receipt.update(rdram_bytes=len(ram), tmem_bytes=len(texture),
                           rdram_sha256=sha256(actual).hexdigest(),
                           tmem_sha256=sha256(actual_tmem).hexdigest())
        return actual


def controls(runner):
    ram = bytes(range(256)) * 16384
    tex = logical_tmem(bytes(range(256)) * 16)
    receipt = {}
    if tex[:4] != bytes([3, 2, 1, 0]) or run(runner, SYNC, ram, tex, receipt=receipt) != ram:
        raise ValueError("sync-only identity failed")
    changed = ram[:-1] + bytes([ram[-1] ^ 1])
    fault = byte_differences(ram, run(runner, SYNC, changed, tex))
    if fault != dict(
            different_bytes=1, first_byte=len(ram) - 1, expected=255, actual=254):
        raise ValueError("failed single-bit control")
    rejected = []
    for a, b in ((ram[:-1], tex), (ram + b'x', tex), (ram, tex[:-1]), (ram, tex + b'x')):
        run(runner, SYNC, a, b, reject=True)
        rejected.append([len(a), len(b)])
    return dict(sync=receipt, fault=fault, rejected_lengths=rejected)


def check_cases(cases):
    expected = {
        "copy-16bpp-fb16-0": "copy",
        "copy-8bpp-fb8-0": "copy",
        "copy-16bpp-fb4-0": "copy",
        "tex-rect-0": "copy",
        "tex-rect-i8-0": "1cycle-textured",
        "tex-rect-i8-1": "1cycle-textured",
        "interpolation-color-texture-rgba4-0": "1cycle-textured",
        "texture-convert-1cycle-RGBAplain-0": "1cycle-textured",
    }
    if len(cases) != len(expected) or {c["case"]: c["family"] for c in cases} != expected:
        raise ValueError("unexpected texture case or family")


def replay(runner, cases):
    manifest = json.loads((HERE / "upstream-texture.json").read_text())
    if (manifest["revision"], manifest["angrylion_revision"]) != (REVISION, ANGRYLION_REVISION):
        raise ValueError("unexpected upstream revision")
    check_cases(manifest["cases"])
    checks = controls(runner)
    rows = []
    for case in manifest["cases"]:
        name = case["case"]
        commands = (cases / (name + ".dpc")).read_bytes()
        ram, raw, expected = (gzip.decompress((cases / (name + ext)).read_bytes())
                              for ext in (".init_rdram.gz", ".init_tmem.gz", ".rdram.gz"))
        for label, data in (("commands", commands), ("init_rdram", ram),
                            ("init_tmem", raw), ("expected_rdram", expected)):
            if sha256(data).hexdigest() != case[label + "_sha256"]:
                raise ValueError(f"{name}: corrupt {label}")
        tex = logical_tmem(raw)
        sync = {}
        initial = run(runner, SYNC, ram, tex, receipt=sync)
        if initial != ram:
            raise ValueError(f"{name}: initial state mismatch")
        oracle_changes = byte_differences(initial, expected)["different_bytes"]
        if name == "copy-16bpp-fb4-0" and oracle_changes != 14538:
            raise ValueError("unexpected fb4 no-op mismatch count")
        actual = run(runner, commands, ram, tex)
        rows.append(dict(case=name, family=case["family"], passed=actual == expected,
                         actual_sha256=sha256(actual).hexdigest(),
                         changed_bytes=byte_differences(ram, actual)["different_bytes"],
                         sync=sync, oracle_changes=oracle_changes,
                         **byte_differences(expected, actual)))
    return dict(runner_sha256=sha256(runner.read_bytes()).hexdigest(), controls="pass",
                checks=checks, passed=sum(row["passed"] for row in rows), cases=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runner", type=Path)
    parser.add_argument("cases", type=Path)
    args = parser.parse_args()
    result = replay(args.runner.resolve(), args.cases)
    print(json.dumps(result, indent=2))
    raise SystemExit(int(result["passed"] != 8))
