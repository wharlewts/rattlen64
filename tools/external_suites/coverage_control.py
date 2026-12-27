"""Locate CoverageTest residuals without changing any suite verdict."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import tempfile

from run_external_suites import capture_result, decode_png_rgb, sha256_or_none

FILES = {
    "CoverageTest.N64": "1b60cbc74306218312b198c1902069be789ce9f01c2f744e646f1b50ee0207a3",
    "CoverageTest.png": "86915215445b6e0547870fe55d19571ce9f87a6e6779cce380f7c61b6ceb7d56",
    "FB.rgba": "86fa9da0677cae1d111d42fb494707c2423e028d3713807878ed707b8cab38ce",
    "FB.png": "1d92975d956561e3505b68229dbdaf0baeb7379682a2a87a94dfd2e9b3fb02bb",
}
W, H, LIMIT = 320, 237, 20_000_000


def residuals(frame, reference, width, height):
    """Compare RGB and retain the coverage bits of each mismatching pixel."""
    n = width * height
    if min(width, height) < 1 or len(frame) != 4*n or len(reference) != 3*n:
        raise ValueError("invalid frame dimensions")
    rows, coverage, changes = Counter(), Counter(), Counter()
    toward = dict(up=0, down=0, left=0, right=0)
    for i in range(n):
        x, y = i % width, i // width
        a, b = 4*i, 3*i
        if frame[a:a+3] == reference[b:b+3]:
            continue
        rows[y] += 1
        coverage[frame[a+3] >> 5] += 1
        for ch in range(3):
            value = frame[a+ch]
            delta = reference[b+ch] - value
            if not delta:
                continue
            changes[delta] += 1
            for name, offset, inside in (
                ("up", -width, y > 0), ("down", width, y+1 < height),
                ("left", -1, x > 0), ("right", 1, x+1 < width)
            ):
                if inside and delta * (frame[a+ch+4*offset] - value) > 0:
                    toward[name] += 1
    return dict(mismatched_pixels=sum(rows.values()), rows=rows, coverage=coverage,
                channel_changes=changes, toward_neighbor=toward)


def capture(folder, runner, pipeline, filtered):
    with tempfile.TemporaryDirectory() as tmp:
        frame = Path(tmp) / "capture.rgba"
        cmd = [runner, folder / "CoverageTest.N64", str(LIMIT), frame, str(W), str(H)]
        if pipeline:
            cmd.append("--pipeline")
        if filtered:
            cmd.append("--vi-filter")
        out = subprocess.check_output(cmd, text=True, timeout=180)
        steps, halt, address = capture_result(out, LIMIT, pipeline, filtered)
        if halt != "self_loop" or address != 0x100000:
            raise ValueError("unexpected guest stop or framebuffer")
        return steps, frame.read_bytes()


def run(folder, runner):
    if any(sha256_or_none(folder / name) != digest for name, digest in FILES.items()):
        raise ValueError("expected the four pinned CoverageTest inputs")
    source = (folder / "FB.rgba").read_bytes()
    w, h, png = decode_png_rgb(folder / "FB.png")
    if (w, h) != (W, H) or residuals(source, png, w, h)["mismatched_pixels"]:
        raise ValueError("source PNG disagrees with RGB channels in FB.rgba")
    w, h, ref = decode_png_rgb(folder / "CoverageTest.png")
    if (w, h) != (W, H):
        raise ValueError("wrong reference dimensions")
    results = []
    for pipeline in (False, True):
        steps, raw = capture(folder, runner, pipeline, False)
        end, filtered = capture(folder, runner, pipeline, True)
        if steps != end or raw != source or filtered[3::4] != raw[3::4]:
            raise ValueError("source frame, coverage or termination differs")
        results.append(dict(pipeline=pipeline, steps=steps, raw=residuals(raw, ref, w, h),
                            filtered=residuals(filtered, ref, w, h)))
    return dict(inputs=FILES, runner_sha256=sha256_or_none(runner), domain="I_boot",
                reset="cold post-IPL3", memory_bytes=8 << 20, controllers="none",
                timing="UNPINNED", max_steps=LIMIT, results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--runner", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.folder, args.runner.resolve()), indent=2))
