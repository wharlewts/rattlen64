"""Compare the native RGBA32 coverage stage with a sorted-neighbor calculation.

Run only on temporary copies of the pinned post-IPL3 CoverageTest image.
The two generated frames share RGB channels and differ in coverage.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

from coverage_control import FILES, H, LIMIT, W, capture
from run_external_suites import decode_png_rgb, sha256_or_none


def pattern(partial):
    """Two orthogonal ramps and high-contrast edges in both directions."""
    frame = bytearray()
    for y in range(H):
        for x in range(W):
            coverage = (3*x + 5*y) % 8 if partial and (x + y) % 3 == 0 else 7
            edge = ((x // 37) ^ (y // 29)) & 1
            frame.extend((x * 255 // (W - 1), y * 255 // (H - 1), 255*edge, coverage << 5))
    return bytes(frame)


def reference(frame, width, height):
    """Independent order statistics for the modeled six taps, no rescaling."""
    if min(width, height) < 1 or len(frame) != 4*width*height:
        raise ValueError("bad RGBA dimensions")
    result = bytearray(frame)
    for i in range(0, len(frame), 4):
        weight = 7 - (frame[i+3] >> 5)
        if not weight:
            continue
        y, x = divmod(i // 4, width)
        # Two copies of the center require at least two full neighbors
        # on one side of its value before that side can contribute.
        taps = [i, i]
        for dx, dy in ((-2, 0), (2, 0), (-1, -1), (1, -1), (-1, 1), (1, 1)):
            if 0 <= x+dx < width and 0 <= y+dy < height:
                j = 4 * ((y+dy)*width + x+dx)
                if frame[j+3] >> 5 == 7:
                    taps.append(j)
        for channel in range(3):
            values = sorted(frame[j+channel] for j in taps)
            old = frame[i+channel]
            delta = values[1] + values[-2] - 2*old
            result[i+channel] = old + (delta*weight + 4) // 8
    return bytes(result)


def differences(a, b):
    if len(a) != len(b) or len(a) % 4:
        raise ValueError("unaligned captures")
    return sum(a[i:i+4] != b[i:i+4] for i in range(0, len(a), 4))


def shifted(frame, width):
    """Negative control with a uniform 1/32 phase toward the row below."""
    result = bytearray(frame)
    stride = width * 4
    for i in range(len(frame) - stride):
        if i % 4 != 3:
            result[i] += (frame[i+stride] - frame[i] + 16) // 32
    return bytes(result)


def run(folder, runner):
    if any(sha256_or_none(folder / name) != digest for name, digest in FILES.items()):
        raise ValueError("expected the pinned CoverageTest files")
    rom = (folder / "CoverageTest.N64").read_bytes()
    source = (folder / "FB.rgba").read_bytes()
    if len(source) != 4*W*H or rom.count(source) != 1:
        raise ValueError("missing or ambiguous DMA source")
    w, h, png = decode_png_rgb(folder / "CoverageTest.png")
    if (w, h) != (W, H):
        raise ValueError("unexpected PNG dimensions")
    rows = []
    for name, data in (("original", source), ("full", pattern(False)), ("partial", pattern(True))):
        image = rom.replace(source, data, 1)
        expected = reference(data, W, H)
        changes = differences(data, expected)
        phase_errors = differences(expected, shifted(expected, W))
        if not phase_errors or (changes == 0) != (name == "full"):
            raise ValueError("uninformative coverage or phase control")
        row = dict(name=name, sha256=hashlib.sha256(image).hexdigest(),
                   changed_pixels=changes, phase_control_errors=phase_errors, captures=[])
        if name == "original":
            row["png_errors"] = sum(expected[4*i:4*i+3] != png[3*i:3*i+3] for i in range(W*H))
        for pipeline in (False, True):
            with tempfile.TemporaryDirectory() as scratch:
                path = Path(scratch)
                (path / "CoverageTest.N64").write_bytes(image)
                steps, raw = capture(path, runner, pipeline, False)
                stop, filtered = capture(path, runner, pipeline, True)
            if steps != stop or raw != data or filtered != expected:
                raise ValueError(f"{name} pipeline={pipeline} capture differs from the model")
            row["captures"].append(dict(pipeline=pipeline, steps=steps))
        rows.append(row)
    return dict(domain="I_boot", memory_bytes=8 << 20, reset="cold post-IPL3",
                controllers="none", timing="UNPINNED", max_steps=LIMIT,
                runner_sha256=sha256_or_none(runner), results=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--runner", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.folder, args.runner.resolve()), indent=2))
