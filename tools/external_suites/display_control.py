"""Compare same-size PNGs with two fixed capture paths. Never changes suite scores."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile

from run_external_suites import capture_result, decode_png_rgb, sha256_or_none, step_budget


def active_rows(out, width, height):
    """Require progressive RGBA16/32 with integral extent and no source offsets."""
    rows = re.findall(
        r"^VI_GEOMETRY ctrl=(\d+) width=(\d+) h_start=(\d+) v_start=(\d+) "
        r"x_scale=(\d+) y_scale=(\d+)$", out, re.M)
    if len(rows) != 1:
        raise ValueError("missing or ambiguous geometry")
    ctrl, stride, hx, vy, xs, ys = map(int, rows[0])
    w = (hx & 0x3ff) - (hx >> 16)
    h = (vy & 0x3ff) - (vy >> 16)
    active, frac = divmod(h * ys, 2048)
    if (ctrl & 0x43 not in (2, 3) or stride != width or w != 2 * width
            or xs != 512 or not 0 < ys <= 4095 or frac or not 0 < active <= height):
        raise ValueError("unsupported display geometry")
    return active


def differences(frame, ref, w, h, active):
    """Count every RGB mismatch at native size and after retaining even raster lines."""
    if len(frame) != 4 * w * h or len(ref) != 3 * w * h or not 0 < active <= h:
        raise ValueError("inconsistent frame dimensions")
    native = even = 0
    for y in range(h):
        # Nearest pixel center on a 2w by 2h raster, then take (2x, 2y).
        # With the same horizontal source width, the source column is x.
        sy = ((4 * y + 1) * active) // (4 * h)
        for x in range(w):
            i = y * w + x
            j = sy * w + x
            rgb = ref[3*i:3*i+3]
            native += frame[4*i:4*i+3] != rgb
            even += frame[4*j:4*j+3] != rgb
    return dict(native=native, even=even, pixels=w*h, active_rows=active)


def size_mismatch(test, w, h):
    det = test["detection"]
    if (w, h) != (det["width"], det["height"]):
        return dict(id=test["id"], reason="different dimensions",
                    capture=[det["width"], det["height"]], reference=[w, h])
    return None


def capture(test, runner, pipeline, w, h, ref):
    limit = step_budget(test, pipeline, 0)
    with tempfile.TemporaryDirectory() as tmp:
        frame = Path(tmp) / "display.rgba"
        cmd = [runner, test["rom_path"], str(limit), frame, str(w), str(h), "--vi-filter"]
        if pipeline:
            cmd.append("--pipeline")
        out = subprocess.check_output(cmd, text=True, timeout=300)
        capture_result(out, limit, pipeline, True)
        actual = active_rows(out, w, h)
        stats = differences(frame.read_bytes(), ref, w, h, actual)
    return dict(id=test["id"], pipeline=pipeline, limit=limit, runner_output=out, **stats)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--runner", type=Path, required=True)
    args = ap.parse_args()
    results = []
    excluded = []
    seen = set()
    for t in json.loads(args.manifest.read_text())["tests"]:
        d = t["detection"]
        if d["mechanism"] != "framebuffer_ref_png":
            continue
        if t["id"] in seen:
            raise ValueError("duplicate case " + t["id"])
        seen.add(t["id"])
        if (not t["sha256"] or sha256_or_none(t["rom_path"]) != t["sha256"]
                or not d["ref_png_sha256"] or sha256_or_none(d["ref_png"]) != d["ref_png_sha256"]):
            raise ValueError("input digest mismatch for " + t["id"])
        w, h, ref = decode_png_rgb(d["ref_png"])
        skipped = size_mismatch(t, w, h)
        if skipped:
            excluded.append(skipped)
            continue
        for pipeline in (False, True):
            row = capture(t, args.runner.resolve(), pipeline, w, h, ref)
            results.append(dict(row, sha256=t["sha256"], png_sha256=d["ref_png_sha256"]))
    if not results:
        ap.error("no same-size PNG pairs")
    print(json.dumps(dict(runner_sha256=sha256_or_none(args.runner), excluded=excluded, results=results), indent=2))


if __name__ == "__main__":
    main()
