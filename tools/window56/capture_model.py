"""Diagnostic fit for CoverageTest. Never modify the image or the suite verdict."""

import argparse
import json
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "external_suites"))
from coverage_control import FILES, H, W, capture
from coverage_patterns import reference
from run_external_suites import decode_png_rgb, sha256_or_none


@lru_cache(maxsize=65536)
def quantize(n):
    """Truncate nonnegative n/(255*256) to binary16, then round to RGB8."""
    if not 0 <= n <= 255 * 256:
        raise ValueError("channel out of range")
    if not n:
        return 0
    # For normal inputs in [2^-k, 2^(-k+1)), spacing is 2^(-10-k).
    # Subnormal spacing never falls below 2^-24.
    k = 0
    while (n << k) < 255 * 256:
        k += 1
    scale = 1 << min(24, 10 + k)
    units = (n * scale) // (255 * 256)
    return (units * 255 + scale // 2) // scale


def compare(frame, target):
    if len(frame) != 4 * W * H or len(target) != 3 * W * H:
        raise ValueError("expected complete 320 by 237 frames")
    counts = {
        name: [0, 0]
        for name in (
            "native",
            "truncate_only",
            "blend_only",
            "both",
            "reverse",
            "uniform",
        )
    }
    for i in range(W * H):
        y = i // W
        below = i + (W if y < H - 1 else 0)
        above = i - (W if y else 0)
        phase = (y + 128) // 256
        changes = dict.fromkeys(counts, 0)
        for channel in range(3):
            a = frame[4 * i + channel]
            b = frame[4 * below + channel]
            c = frame[4 * above + channel]
            expected = target[3 * i + channel]
            n = 256 * a + phase * (b - a)
            values = {
                "native": a,
                "truncate_only": quantize(256 * a),
                "blend_only": (n + 128) // 256,
                "both": quantize(n),
                "reverse": quantize(256 * a + phase * (c - a)),
                "uniform": quantize(255 * a + b),
            }
            for name, value in values.items():
                changes[name] += value != expected
        for name, changed in changes.items():
            counts[name][0] += changed != 0
            counts[name][1] += changed
    return {name: {"pixels": p, "channels": c} for name, (p, c) in counts.items()}


def run(folder, runner, geometry=None, bypass=None):
    for name, digest in FILES.items():
        if sha256_or_none(folder / name) != digest:
            raise ValueError("input changed: " + name)
    width, height, target = decode_png_rgb(folder / "CoverageTest.png")
    if (width, height) != (W, H):
        raise ValueError("unexpected reference dimensions")
    raw = (folder / "FB.rgba").read_bytes()
    native = reference(raw, W, H)
    results = []
    for pipeline in (False, True):
        steps, original = capture(folder, runner, pipeline, False)
        end, frame = capture(folder, runner, pipeline, True)
        if steps != end or original != raw or frame != native:
            raise ValueError(
                "guest output disagrees with the independent native filter"
            )
        if geometry is not None and capture(folder, geometry, pipeline, True) != (
            steps,
            frame,
        ):
            raise ValueError("display geometry affected the dump")
        if bypass is not None and (
            capture(folder, bypass, pipeline, True) != (steps, raw) or raw == frame
        ):
            raise ValueError("AA bypass did not restore the source")
        counts = compare(frame, target)
        results.append({"pipeline": pipeline, "steps": steps, "differences": counts})
    return {
        "inputs": FILES,
        "runner_sha256": sha256_or_none(runner),
        "diagnostic_runners": {
            name: sha256_or_none(path)
            for name, path in (("geometry", geometry), ("bypass", bypass))
            if path is not None
        },
        "raw_to_filtered_pixels": sum(
            raw[i : i + 4] != native[i : i + 4] for i in range(0, len(raw), 4)
        ),
        "results": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("runner", type=Path)
    parser.add_argument("--geometry", type=Path)
    parser.add_argument("--bypass", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            run(
                args.folder,
                args.runner.resolve(),
                args.geometry.resolve() if args.geometry else None,
                args.bypass.resolve() if args.bypass else None,
            ),
            indent=2,
        )
    )
