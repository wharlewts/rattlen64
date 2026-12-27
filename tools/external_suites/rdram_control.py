"""Run a temporary XOR control for the PeterLemon RDRAM range probe.

Only for the post-IPL3 emulator runner. The original ROM and reference
are read-only. This is a separate experiment outside the suite score.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from run_external_suites import capture_result, eval_pixel_vs_png, sha256_or_none

ORIGINAL = "c64e1b484bd53e924c2f4cd08b4c701e82dcdcb50668b9346baa6df1c843e1cb"
CONTROL = "443c6d41fa4304c13e5d303e3949964895b19123fc230b16c014521d38bdc81d"
REFERENCE = "e02d925d15f760da4716c2ba2c595ed8068ba2494fb71c880dd1c71834a7366d"
LIMIT = 900_000_000


def observed_contrast(original, control):
    """An unchanged or reversed result needs a new investigation."""
    return (not original["reference_match"] and control["reference_match"]
            and original["steps"] > control["steps"]
            and original["frame_sha256"] != control["frame_sha256"])


def run(rom, runner):
    png = rom.with_suffix(".png")
    data = bytearray(rom.read_bytes())
    if hashlib.sha256(data).hexdigest() != ORIGINAL or sha256_or_none(png) != REFERENCE:
        raise ValueError("RDRAMTest image or reference differs from the pinned pair")
    # With s2 = -1, NOR always yields zero. XOR instead complements s0.
    if data[0x1354:0x1358] != bytes.fromhex("02128027"):
        raise ValueError("expected nor s0,s0,s2")
    data[0x1357] = 0x26
    if hashlib.sha256(data).hexdigest() != CONTROL:
        raise ValueError("unexpected control image")
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        image = Path(tmp) / "range-control.z64"
        image.write_bytes(data)
        for pipeline in (False, True):
            pair = []
            for label, source in (("nor", rom), ("xor", image)):
                frame = Path(tmp) / f"{label}-{int(pipeline)}.rgba"
                cmd = [runner, source, str(LIMIT), frame, "320", "240", "--vi-filter"]
                if pipeline:
                    cmd.append("--pipeline")
                out = subprocess.check_output(cmd, text=True, timeout=240)
                steps, halt, _ = capture_result(out, LIMIT, pipeline, True)
                raw = frame.read_bytes()
                if len(raw) != 320 * 240 * 4 or halt != "self_loop":
                    raise ValueError("missing complete frame or terminal loop")
                ok, detail = eval_pixel_vs_png(raw, 320, 240, str(png), out)
                pair.append(dict(instruction=label, reference_match=ok, detail=detail,
                                 steps=steps, frame_sha256=hashlib.sha256(raw).hexdigest(), runner=out))
            original, control = pair
            contrast = observed_contrast(original, control)
            results.append(dict(pipeline=pipeline, passed=contrast, original=original, control=control))
    return dict(original_sha256=ORIGINAL, control_sha256=CONTROL, reference_sha256=REFERENCE,
                domain="I_boot", reset="cold post-IPL3", memory_bytes=8 << 20, controllers="none",
                max_steps=LIMIT, runner_sha256=sha256_or_none(runner), results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rom", type=Path, required=True)
    parser.add_argument("--runner", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.rom, args.runner.resolve())
    print(json.dumps(report, indent=2))
    raise SystemExit(int(not all(item["passed"] for item in report["results"])))
