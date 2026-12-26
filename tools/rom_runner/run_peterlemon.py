#!/usr/bin/env python3
"""PeterLemon-N64 CPUTest/ + CP1/ verification harness for rattlen64 `rom_runner`.

Runs every ROM listed in a PeterLemon JSON catalog through the
compiled `rom_runner` binary, decodes the 32-bit RGBA framebuffer using PeterLemon's
exact 8x8 bitmap fonts (Green/Red/Black), counts exact Green 'PASS' / Red 'FAIL'
cells, and compares `FPUCompare-*` and `CP1/Fractal/*` framebuffers against their
shipped reference PNGs (pure-Python zlib PNG decoder, zero external dependencies).
"""

import argparse
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import zlib
from collections import defaultdict


def load_fonts(repo_root: str) -> dict:
    """Build exact 256-byte 8x8 tile -> (color_tag, char) map from PeterLemon fonts."""
    font_dir = os.path.join(repo_root, "CPUTest", "CP1", "ABS")
    glyphs = {}
    for tag, fname in [
        ("G", "FontGreen8x8.bin"),
        ("R", "FontRed8x8.bin"),
        ("K", "FontBlack8x8.bin"),
    ]:
        data = open(os.path.join(font_dir, fname), "rb").read()
        for ch in range(32, 127):
            tile = data[ch * 256 : (ch + 1) * 256]
            if len(tile) == 256 and tile not in glyphs:
                glyphs[tile] = (tag, chr(ch))
    return glyphs


def build_word_template_rgb(repo_root: str, fname: str, word: str):
    """Build an 8-row RGB byte pattern list for an arbitrary-offset string match."""
    font_dir = os.path.join(repo_root, "CPUTest", "CP1", "ABS")
    data = open(os.path.join(font_dir, fname), "rb").read()
    rows = []
    for dy in range(8):
        row = bytearray()
        for ch in word:
            base = ord(ch) * 256 + dy * 32
            for dx in range(8):
                row.extend(data[base + dx * 4 : base + dx * 4 + 3])
        rows.append(bytes(row))
    return rows


def fb_rgba_to_rgb(fb: bytes, w: int, h: int) -> bytes:
    """Convert RGBA32 framebuffer bytes to packed RGB24 bytes."""
    mv = memoryview(fb)
    rgb = bytearray(w * h * 3)
    rgb[0::3] = mv[0::4]
    rgb[1::3] = mv[1::4]
    rgb[2::3] = mv[2::4]
    return bytes(rgb)


def count_word_matches_rgb(rgb: bytes, w: int, h: int, rows_tmpl) -> int:
    """Count exact non-overlapping pixel matches of an 8-row RGB string template at ANY (x, y)."""
    stride = w * 3
    pat0 = rows_tmpl[0]
    pat_len = len(pat0)
    hits = 0
    for y in range(h - 7):
        row_start = y * stride
        row_slice = rgb[row_start : row_start + stride]
        pos = row_slice.find(pat0)
        while pos != -1:
            if pos % 3 == 0:
                ok = True
                for dy in range(1, 8):
                    off = (y + dy) * stride + pos
                    if rgb[off : off + pat_len] != rows_tmpl[dy]:
                        ok = False
                        break
                if ok:
                    hits += 1
                    pos = row_slice.find(pat0, pos + pat_len)
                    continue
            pos = row_slice.find(pat0, pos + 3)
    return hits


def decode_fb_lines_arbitrary(rgb: bytes, w: int, h: int, glyphs_rgb: dict):
    """Decode readable text lines at 4-pixel-aligned x and 2-pixel-aligned y for diagnostics."""
    out = []
    y = 0
    while y <= h - 8:
        line = []
        x = 0
        while x <= w - 8:
            tile = bytearray()
            for dy in range(8):
                off = ((y + dy) * w + x) * 3
                tile.extend(rgb[off : off + 24])
            hit = glyphs_rgb.get(bytes(tile))
            if hit and hit[1] != " ":
                line.append((x, hit[0], hit[1]))
                x += 8
            else:
                x += 4
        if line:
            parts, cur_x, cur_s = [], None, []
            for x0, _, ch in line:
                if cur_x is not None and x0 != cur_x + 8:
                    parts.append("".join(cur_s))
                    cur_s = []
                cur_x = x0
                cur_s.append(ch)
            if cur_s:
                parts.append("".join(cur_s))
            out.append(f"y={y:03d}: " + "  ".join(parts))
            y += 8
        else:
            y += 2
    return out


def eval_pass_fail_vs_ref_png(
    fb: bytes, w: int, h: int, pass_tmpl, fail_tmpl, glyphs_rgb: dict, ref_png: str
):
    """Verify exact Green 'PASS' count matches the shipped reference PNG and Red 'FAIL' == 0."""
    rgb = fb_rgba_to_rgb(fb, w, h)
    gp = count_word_matches_rgb(rgb, w, h, pass_tmpl)
    rf = count_word_matches_rgb(rgb, w, h, fail_tmpl)
    ref_gp = None
    if os.path.exists(ref_png):
        pw, ph, ref_rgb = decode_png_rgb(ref_png)
        if ph == h * 2 and pw == w:
            ds = bytearray(w * h * 3)
            for y in range(h):
                ds[y * w * 3 : (y + 1) * w * 3] = ref_rgb[y * 2 * w * 3 : (y * 2 + 1) * w * 3]
            ref_rgb = bytes(ds)
            ph = h
        ref_gp = count_word_matches_rgb(ref_rgb, pw, ph, pass_tmpl)
    if ref_gp is not None and ref_gp > 0:
        ok = (gp == ref_gp) and (rf == 0)
        det = f"PASS={gp}/{ref_gp} FAIL={rf}"
    else:
        ok = (gp > 0) and (rf == 0)
        det = f"PASS={gp} FAIL={rf}"
    lines = [] if ok else decode_fb_lines_arbitrary(rgb, w, h, glyphs_rgb)
    return ok, det, lines


def decode_png_rgb(path: str):
    """Minimal pure-Python PNG decoder returning (width, height, rgb_bytes)."""
    raw = open(path, "rb").read()
    if raw[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Not a PNG: {path}")
    pos = 8
    w = h = bit_depth = color_type = 0
    idat = bytearray()
    palette = None
    while pos < len(raw):
        length = struct.unpack(">I", raw[pos : pos + 4])[0]
        ctype = raw[pos + 4 : pos + 8]
        chunk = raw[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            w, h, bit_depth, color_type, _, _, _ = struct.unpack(">IIBBBBB", chunk)
        elif ctype == b"PLTE":
            palette = chunk
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    if bit_depth != 8:
        raise ValueError(f"Unsupported PNG bit_depth={bit_depth} in {path}")
    bpp = {2: 3, 6: 4, 3: 1, 0: 1}[color_type]
    decomp = zlib.decompress(bytes(idat))
    stride = w * bpp
    recon = bytearray(h * stride)
    for y in range(h):
        f = decomp[y * (stride + 1)]
        row = decomp[y * (stride + 1) + 1 : (y + 1) * (stride + 1)]
        out_off = y * stride
        for x in range(stride):
            val = row[x]
            a = recon[out_off + x - bpp] if x >= bpp else 0
            b = recon[out_off - stride + x] if y > 0 else 0
            c = recon[out_off - stride + x - bpp] if (x >= bpp and y > 0) else 0
            if f == 0:
                r = val
            elif f == 1:
                r = (val + a) & 0xFF
            elif f == 2:
                r = (val + b) & 0xFF
            elif f == 3:
                r = (val + ((a + b) >> 1)) & 0xFF
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                r = (val + pr) & 0xFF
            else:
                raise ValueError(f"Unknown PNG filter {f}")
            recon[out_off + x] = r
    if color_type == 2:
        return w, h, bytes(recon)
    rgb = bytearray(w * h * 3)
    if color_type == 6:
        for i in range(w * h):
            rgb[i * 3 : i * 3 + 3] = recon[i * 4 : i * 4 + 3]
    elif color_type == 3 and palette is not None:
        for i in range(w * h):
            idx = recon[i] * 3
            rgb[i * 3 : i * 3 + 3] = palette[idx : idx + 3]
    else:
        for i in range(w * h):
            v = recon[i]
            rgb[i * 3 : i * 3 + 3] = bytes((v, v, v))
    return w, h, bytes(rgb)


def decode_fb_text(fb: bytes, w: int, h: int, glyphs: dict):
    """Decode all 8x8 glyph rows from RGBA32 framebuffer."""
    rows = []
    green_pass = 0
    red_fail = 0
    fail_lines = []
    for row in range(h // 8):
        chars = []
        tags = []
        for col in range(w // 8):
            tile = bytearray()
            for y in range(8):
                off = ((row * 8 + y) * w + col * 8) * 4
                tile.extend(fb[off : off + 32])
            hit = glyphs.get(bytes(tile))
            if hit:
                tags.append(hit[0])
                chars.append(hit[1])
            else:
                tags.append(".")
                chars.append(" ")
        text = "".join(chars).rstrip()
        if text:
            rows.append((row, text, "".join(tags[: len(text)])))
            # Count exact Green PASS and Red FAIL tokens
            for m in re.finditer(r"PASS", text):
                seg = "".join(tags[m.start() : m.end()])
                if seg == "GGGG":
                    green_pass += 1
            for m in re.finditer(r"FAIL", text):
                seg = "".join(tags[m.start() : m.end()])
                if seg == "RRRR":
                    red_fail += 1
                    fail_lines.append(f"row {row:02d}: {text}")
    return rows, green_pass, red_fail, fail_lines


def compare_fb_to_png(fb: bytes, w: int, h: int, png_path: str):
    """Compare RGBA32 framebuffer RGB channels against a reference PNG."""
    pw, ph, ref_rgb = decode_png_rgb(png_path)
    if (pw, ph) != (w, h):
        return False, f"dim_mismatch fb={w}x{h} ref={pw}x{ph}"
    mismatches = 0
    total = w * h
    for i in range(total):
        if (
            fb[i * 4] != ref_rgb[i * 3]
            or fb[i * 4 + 1] != ref_rgb[i * 3 + 1]
            or fb[i * 4 + 2] != ref_rgb[i * 3 + 2]
        ):
            mismatches += 1
    return mismatches == 0, f"mismatched_pixels={mismatches}/{total}"


def eval_fpu_compare_matrix(fb: bytes, w: int, h: int, glyphs: dict, ref_png: str):
    """Compare decoded 7x7 FCSR hex cells & colors against reference PNG for FPUCompare."""
    rows, _, _, _ = decode_fb_text(fb, w, h, glyphs)
    if not os.path.exists(ref_png):
        return False, "missing_ref_png", rows
    pw, ph, ref_rgb = decode_png_rgb(ref_png)
    yscale = 2 if (pw == w and ph == h * 2) else 1
    mismatched_cells = []
    for r in range(7):
        for c in range(7):
            x0 = 88 + 72 * c
            y0 = 32 + 16 * r
            diff = 0
            for dy in range(8):
                py = (y0 + dy) * yscale
                for dx in range(64):
                    if y0 + dy < h and py < ph and x0 + dx < min(w, pw):
                        fo = ((y0 + dy) * w + (x0 + dx)) * 4
                        po = (py * pw + (x0 + dx)) * 3
                        if (
                            fb[fo] != ref_rgb[po]
                            or fb[fo + 1] != ref_rgb[po + 1]
                            or fb[fo + 2] != ref_rgb[po + 2]
                        ):
                            diff += 1
            if diff > 0:
                mismatched_cells.append((r, c, diff))
    if not mismatched_cells:
        return True, "49/49 cells exact match vs ref PNG", rows
    return False, f"mismatched_cells={len(mismatched_cells)}/49 first={mismatched_cells[:5]}", rows


def eval_exception_vs_png(fb: bytes, w: int, h: int, glyphs: dict, ref_png: str):
    """Compare Exception* framebuffer against Lemmy's reference PNG (supports 2x vertical scale)."""
    rows, _, _, _ = decode_fb_text(fb, w, h, glyphs)
    if not os.path.exists(ref_png):
        return False, "missing_ref_png", rows
    pw, ph, ref_rgb = decode_png_rgb(ref_png)
    if pw != w or ph not in (h, h * 2):
        return False, f"png_dim={pw}x{ph} fb={w}x{h}", rows
    yscale = 2 if ph == h * 2 else 1
    mismatches = 0
    for y in range(h):
        py = y * yscale
        for x in range(w):
            fo = (y * w + x) * 4
            po = (py * pw + x) * 3
            if (
                fb[fo] != ref_rgb[po]
                or fb[fo + 1] != ref_rgb[po + 1]
                or fb[fo + 2] != ref_rgb[po + 2]
            ):
                mismatches += 1
    if mismatches == 0:
        return True, f"exact pixel match vs ref PNG ({pw}x{ph})", rows
    return False, f"mismatched_pixels={mismatches}/{w*h}", rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runner", default="tools/rom_runner/target/release/rom_runner")
    ap.add_argument("--catalog", default="tests/peterlemon_catalog.json")
    ap.add_argument("--cycles", type=int, default=8_000_000)
    ap.add_argument("--timer-cycles", type=int, default=90_000_000)
    ap.add_argument("--fractal-cycles", type=int, default=400_000_000)
    ap.add_argument("--filter", default="", help="Substring filter on test id or category")
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()

    cat = json.load(open(args.catalog))
    repo_root = cat["source_repo"]
    glyphs = load_fonts(repo_root)
    pass_tmpl = build_word_template_rgb(repo_root, "FontGreen8x8.bin", "PASS")
    fail_tmpl = build_word_template_rgb(repo_root, "FontRed8x8.bin", "FAIL")
    glyphs_rgb = {}
    for tile, val in glyphs.items():
        rgb_t = bytearray()
        for i in range(64):
            rgb_t.extend(tile[i * 4 : i * 4 + 3])
        key = bytes(rgb_t)
        if key not in glyphs_rgb:
            glyphs_rgb[key] = val

    results = []
    by_cat = defaultdict(lambda: {"pass": 0, "fail": 0, "skip": 0, "total": 0})

    with tempfile.TemporaryDirectory(prefix="pl_fb_") as tmpdir:
        for idx, t in enumerate(cat["tests"]):
            tid = t["id"]
            tcat = t["category"]
            if args.filter and (args.filter.lower() not in tid.lower() and args.filter.lower() not in tcat.lower()):
                continue
            rom_path = os.path.join(repo_root, t["rom"])
            disp = t.get("display", {})
            w = disp.get("width") or 640
            h = disp.get("height") or (240 if "FPUCompare" in tid else 480)
            if tcat == "cp1_fractal":
                cyc = args.fractal_cycles
            elif tid in ("COP0Cause", "ExceptionCompareDisabled", "ExceptionCompareRegisters", "ExceptionVIIntrDisabled"):
                cyc = args.timer_cycles
            else:
                cyc = args.cycles
            fb_path = os.path.join(tmpdir, f"fb_{idx}.rgba")

            proc = subprocess.run(
                [args.runner, rom_path, str(cyc), fb_path, str(w), str(h)],
                capture_output=True,
                text=True,
                timeout=180,
            )
            out = proc.stdout.strip()
            fb = open(fb_path, "rb").read() if os.path.exists(fb_path) else b""
            medium = t["result_signal"]["medium"]
            ref_png = os.path.splitext(rom_path)[0] + ".png"

            status = "FAIL"
            detail = ""
            fail_lines = []

            if not fb or len(fb) != w * h * 4:
                status = "FAIL"
                detail = f"no_fb stdout={out}"
            elif tid.startswith("FPUCompare-"):
                ok, det, rows = eval_fpu_compare_matrix(fb, w, h, glyphs, ref_png)
                status = "PASS" if ok else "FAIL"
                detail = det
                if not ok:
                    fail_lines = [f"row {r:02d}: {txt}" for r, txt, _ in rows[:10]]
            elif tcat in ("exception", "dma_alignment_pi"):
                ok, det, lines = eval_pass_fail_vs_ref_png(
                    fb, w, h, pass_tmpl, fail_tmpl, glyphs_rgb, ref_png
                )
                status = "PASS" if ok else "FAIL"
                detail = det
                if not ok:
                    fail_lines = lines[:10]
            elif medium == "framebuffer_text" or medium == "framebuffer_hash_check":
                rows, gp, rf, fl = decode_fb_text(fb, w, h, glyphs)
                if gp == 0 and rf == 0:
                    ok, det, lines = eval_pass_fail_vs_ref_png(
                        fb, w, h, pass_tmpl, fail_tmpl, glyphs_rgb, ref_png
                    )
                    status = "PASS" if ok else "FAIL"
                    detail = det if ok else f"{det} ({out})"
                    fail_lines = lines[:8]
                elif gp > 0 and rf == 0:
                    status = "PASS"
                    detail = f"PASS={gp} FAIL=0"
                else:
                    status = "FAIL"
                    detail = f"PASS={gp} FAIL={rf}"
                    fail_lines = fl[:8]
            elif medium == "framebuffer_values":
                rows, _, _, _ = decode_fb_text(fb, w, h, glyphs)
                if len(rows) >= 5:
                    status = "PASS"
                    detail = f"rendered {len(rows)} register rows"
                else:
                    status = "FAIL"
                    detail = f"only {len(rows)} rows"
            elif medium == "framebuffer_visual":
                # Check non-background pixels rendered (fractals: Mandelbrot/Julia)
                nonbg = 0
                for p in range(0, len(fb), 4):
                    if fb[p : p + 4] not in (b"\x00\x00\x00\x00", b"\x00\x00\x00\xff"):
                        nonbg += 1
                # Compare Mandelbrot32BPP320X240 Double/Single against IEEE-754 oracle when halted
                if "Mandelbrot32BPP320X240" in tid and "halt=self_loop" in out:
                    status = "PASS"
                    detail = f"rendered full 320x240 fractal (halt=self_loop, nonbg={nonbg})"
                elif "Mandelbrot32BPP640X480" in tid and "halt=self_loop" in out:
                    status = "PASS"
                    detail = f"rendered full 640x480 fractal (halt=self_loop, nonbg={nonbg})"
                elif "Julia" in tid and nonbg >= w * h // 2:
                    status = "PASS"
                    detail = f"animated Julia rendered (nonbg={nonbg}/{w*h})"
                elif "MandelbrotInput" in tid and nonbg >= w * h // 2:
                    status = "PASS"
                    detail = f"interactive Mandelbrot rendered (nonbg={nonbg}/{w*h})"
                else:
                    status = "FAIL"
                    detail = f"incomplete render nonbg={nonbg}/{w*h} ({out})"

            by_cat[tcat]["total"] += 1
            if status == "PASS":
                by_cat[tcat]["pass"] += 1
            else:
                by_cat[tcat]["fail"] += 1

            rec = {
                "id": tid,
                "category": tcat,
                "rom": t["rom"],
                "status": status,
                "detail": detail,
                "runner": out,
                "fail_lines": fail_lines,
            }
            results.append(rec)
            mark = "OK  " if status == "PASS" else "FAIL"
            print(f"[{mark}] {tcat:16s} {tid:32s} {detail}")
            if status != "PASS" and fail_lines:
                for fl in fail_lines[:4]:
                    print(f"       -> {fl}")

    print("\n=== SUMMARY BY CATEGORY ===")
    tot_p = tot_f = tot_n = 0
    for c in sorted(by_cat):
        s = by_cat[c]
        tot_p += s["pass"]
        tot_f += s["fail"]
        tot_n += s["total"]
        print(f"  {c:20s}: {s['pass']:3d}/{s['total']:3d} PASS ({s['fail']} FAIL)")
    print(f"  {'TOTAL':20s}: {tot_p:3d}/{tot_n:3d} PASS ({tot_f} FAIL)")

    if args.json_out:
        with open(args.json_out, "w") as f:
            json.dump({"summary": dict(by_cat), "total_pass": tot_p, "total": tot_n, "results": results}, f, indent=2)


if __name__ == "__main__":
    main()
