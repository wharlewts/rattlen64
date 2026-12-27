"""Localize CoverageTest and exercise a hypothetical vertical output sampler."""
import argparse
import json
from pathlib import Path

from coverage_control import FILES, H, W, capture
from coverage_patterns import pattern, reference
from run_external_suites import decode_png_rgb, sha256_or_none


def field(frame, width, height, parity, scale):
    """Split output rows by parity after 5-bit interpolation, clamping at bottom."""
    if parity not in (0, 1) or scale <= 0 or len(frame) != width*height*4:
        raise ValueError("invalid field")
    out = bytearray()
    stride = 4*width
    for y in range(parity, height, 2):
        row, fraction = divmod((y*scale) >> 5, 32)
        a = min(row, height-1)*stride
        b = min(row+1, height-1)*stride
        for j in range(stride):
            if j % 4 != 3:
                out.append((frame[a+j]*(32-fraction) + frame[b+j]*fraction + 16) >> 5)
    return bytes(out)


def run(folder, runner):
    if any(sha256_or_none(folder / k) != v for k, v in FILES.items()):
        raise ValueError("CoverageTest input mismatch")
    raw_steps, raw = capture(folder, runner, True, False)
    end, native = capture(folder, runner, True, True)
    if raw_steps != end or raw != (folder / "FB.rgba").read_bytes():
        raise ValueError("unexpected raw capture")
    if native != reference(raw, W, H):
        raise ValueError("unexpected native coverage")
    w, h, png = decode_png_rgb(folder / "CoverageTest.png")
    if (w, h) != (W, H):
        raise ValueError("reference dimensions")
    bad = [i for i in range(W*H) if native[4*i:4*i+3] != png[3*i:3*i+3]]
    if len(bad) != 469:
        raise ValueError("baseline changed")
    i = bad[0]
    # Enumerate all 32 phases at the first disputed pixel.
    below = native[4*(i+W):4*(i+W)+3]
    phases = [f for f in range(32)
              if bytes((a*(32-f)+b*f+16) >> 5
                       for a, b in zip(native[4*i:4*i+3], below)) == png[3*i:3*i+3]]
    rows = []
    for name, frame in [('original', native), ('full', pattern(False)),
                        ('partial', reference(pattern(True), W, H))]:
        for parity in (0, 1):
            unit = field(frame, W, H, parity, 1024)
            half = field(frame, W, H, parity, 512)
            expected = bytearray(b''.join(frame[y*4*W:(y+1)*4*W] for y in range(parity, H, 2)))
            del expected[3::4]
            if unit != expected or half == unit:
                raise ValueError("uninformative scale control")
            changed = sum(half[j:j+3] != unit[j:j+3] for j in range(0, len(unit), 3))
            rows.append([name, parity, changed])
    return dict(runner=sha256_or_none(runner), inputs=FILES, steps=end, total=len(bad),
                x=i % W, y=i // W, first_row_errors=sum(j//W == i//W for j in bad),
                raw=raw[4*i:4*i+4].hex(), native=native[4*i:4*i+4].hex(),
                png=png[3*i:3*i+3].hex(), below=below.hex(),
                matching_phases=phases, parity_scale_changes=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("runner", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.folder, args.runner.resolve()), indent=2))
