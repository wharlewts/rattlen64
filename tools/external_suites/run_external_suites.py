#!/usr/bin/env python3
"""Parallel external N64 hardware conformance runner for `rattlen64`.

Executes tests cataloged in `suite_manifest.json` across independent N64 test suites:
  - `peterlemon`         (125 core PeterLemon-N64 CPUTest/ + CP1/ ROMs)
  - `peterlemon_extra`   (65 additional PeterLemon hardware test ROMs: RSPTest/RDPTest/etc.)
  - `nemu64`             (n64-systemtest v3.0.0 unified ROM via EMUX XLOG / IS-Viewer)
  - `n64-tests`          (26 Dillonb/n64-tests exhaustive CPU instruction ROMs + simpleboot)
  - `n64-systembench`    (rasky/n64-systembench full 35-bench ROM + 5 subsystem slices)
  - `rasky-pi-dma`      (Rasky's PI DMA test with physical N64 measurements)

Parallelizes ROM execution across CPU cores with `ProcessPoolExecutor`
and outputs structured JSON reports.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import time
import zlib
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from generate_manifest import PI_DMA_SHA256


# ---------------------------------------------------------------------------
# Pure-Python PNG & 8x8 bitmap font decoders (zero external dependencies)
# ---------------------------------------------------------------------------
def decode_png_rgb(path: str) -> tuple[int, int, bytes]:
    raw = Path(path).read_bytes()
    if raw[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Not a PNG: {path}")
    pos = 8
    w = h = bit_depth = color_type = 0
    idat = bytearray()
    palette = None
    ended = False
    while pos < len(raw):
        if pos + 12 > len(raw):
            raise ValueError("truncated PNG chunk header")
        length = struct.unpack(">I", raw[pos : pos + 4])[0]
        ctype = raw[pos + 4 : pos + 8]
        if pos + 12 + length > len(raw):
            raise ValueError("truncated PNG chunk")
        chunk = raw[pos + 8 : pos + 8 + length]
        if zlib.crc32(ctype + chunk) != struct.unpack_from(">I", raw, pos + 8 + length)[0]:
            raise ValueError("invalid PNG chunk CRC")
        if pos == 8 and ctype != b"IHDR":
            raise ValueError("missing PNG header")
        pos += 12 + length
        if ctype == b"IHDR":
            if length != 13 or w:
                raise ValueError("invalid PNG header")
            w, h, bit_depth, color_type, compression, method, interlace = struct.unpack(">IIBBBBB", chunk)
            if not w or not h or compression or method or interlace:
                raise ValueError("invalid dimensions or unsupported PNG encoding")
        elif ctype == b"PLTE":
            palette = chunk
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            ended = length == 0 and pos == len(raw)
            break
    if not ended:
        raise ValueError("missing or malformed PNG end")
    if bit_depth != 8:
        raise ValueError(f"Unsupported PNG bit_depth={bit_depth} in {path}")
    bpp = {2: 3, 6: 4, 3: 1, 0: 1, 4: 2}.get(color_type)
    if bpp is None:
        raise ValueError("unsupported PNG color type")
    if color_type == 3 and (not palette or len(palette) % 3 or len(palette) > 768):
        raise ValueError("invalid or missing PNG palette")
    stride = w * bpp
    stream = zlib.decompressobj()
    decomp = stream.decompress(idat)
    if not stream.eof or stream.unused_data or len(decomp) != h * (stride + 1):
        raise ValueError("inconsistent PNG scanlines")
    recon = bytearray(h * stride)
    for y in range(h):
        flt = decomp[y * (stride + 1)]
        row = decomp[y * (stride + 1) + 1 : (y + 1) * (stride + 1)]
        out_off = y * stride
        for x in range(stride):
            val = row[x]
            a = recon[out_off + x - bpp] if x >= bpp else 0
            b = recon[out_off - stride + x] if y > 0 else 0
            c = recon[out_off - stride + x - bpp] if (x >= bpp and y > 0) else 0
            if flt == 0:
                r = val
            elif flt == 1:
                r = (val + a) & 0xFF
            elif flt == 2:
                r = (val + b) & 0xFF
            elif flt == 3:
                r = (val + ((a + b) >> 1)) & 0xFF
            elif flt == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                r = (val + pr) & 0xFF
            else:
                raise ValueError(f"Unknown PNG filter {flt}")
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
            if idx + 3 > len(palette):
                raise ValueError("PNG palette index out of range")
            rgb[i * 3 : i * 3 + 3] = palette[idx : idx + 3]
    else:
        for i in range(w * h):
            v = recon[i * bpp]
            rgb[i * 3 : i * 3 + 3] = bytes((v, v, v))
    return w, h, bytes(rgb)


def fb_rgba_to_rgb(fb: bytes, w: int, h: int) -> bytes:
    mv = memoryview(fb)
    rgb = bytearray(w * h * 3)
    rgb[0::3] = mv[0::4]
    rgb[1::3] = mv[1::4]
    rgb[2::3] = mv[2::4]
    return bytes(rgb)


TIMING_IMAGES = {
    "3ca89bda16376f8796825b4f29d8f91b35bc4cff0cc10519dc7d040596269e35": ("CPU", 42),
    "c558d6f0a1684681a6e3494441d31c3b1215ace23ec46e6c1d9e88d04b1dc354": ("CP1", 40),
}


def read_hex_count(frame, glyphs, row):
    """Read all eight hex digits at x=448, y=24 + 8*row, matching full RGBA tiles."""
    digits = []
    for x in range(448, 512, 8):
        start = 4 * ((24 + row * 8) * 640 + x)
        tile = b"".join(frame[i:i + 32] for i in range(start, start + 8 * 2560, 2560))
        char = glyphs.get(tile)
        if len(tile) != 256 or not char or char not in "0123456789ABCDEF":
            raise ValueError(f"invalid hex glyph at row {row}, x={x}")
        digits.append(char)
    return int("".join(digits), 16)


def timing_counts(frame, font, image):
    """Use only the target column. Earlier emulator measurements are diagnostics."""
    family, n = TIMING_IMAGES[image]
    with Path(__file__).with_name("timing_roms_counts.csv").open(newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["rom"] == family]
    if len(frame) != 640 * 480 * 4 or len(rows) != n or len({r["op"] for r in rows}) != n:
        raise ValueError("mismatched timing image geometry or instruction inventory")
    glyphs = load_single_font(str(font))
    result = []
    for i, row in enumerate(rows):
        actual = read_hex_count(frame, glyphs, i)
        target = int(row["target"])
        result.append(dict(op=row["op"], target=target, actual=actual, delta=actual - target))
    return result


def load_single_font(font_path: str) -> dict[bytes, str]:
    data = Path(font_path).read_bytes()
    glyphs: dict[bytes, str] = {}
    for ch in range(32, 127):
        tile = data[ch * 256 : (ch + 1) * 256]
        if len(tile) == 256 and tile not in glyphs:
            glyphs[tile] = chr(ch)
    return glyphs


def load_peterlemon_fonts(font_dir: str) -> tuple[dict, dict, list[bytes], list[bytes]]:
    glyphs: dict[bytes, tuple[str, str]] = {}
    for tag, fname in [
        ("G", "FontGreen8x8.bin"),
        ("R", "FontRed8x8.bin"),
        ("K", "FontBlack8x8.bin"),
    ]:
        data = (Path(font_dir) / fname).read_bytes()
        for ch in range(32, 127):
            tile = data[ch * 256 : (ch + 1) * 256]
            if len(tile) == 256 and tile not in glyphs:
                glyphs[tile] = (tag, chr(ch))
    glyphs_rgb: dict[bytes, tuple[str, str]] = {}
    for tile, val in glyphs.items():
        rgb_t = bytearray()
        for i in range(64):
            rgb_t.extend(tile[i * 4 : i * 4 + 3])
        key = bytes(rgb_t)
        if key not in glyphs_rgb:
            glyphs_rgb[key] = val

    def word_tmpl(fname: str, word: str) -> list[bytes]:
        data = (Path(font_dir) / fname).read_bytes()
        rows = []
        for dy in range(8):
            row = bytearray()
            for ch in word:
                base = ord(ch) * 256 + dy * 32
                for dx in range(8):
                    row.extend(data[base + dx * 4 : base + dx * 4 + 3])
            rows.append(bytes(row))
        return rows

    return glyphs, glyphs_rgb, word_tmpl("FontGreen8x8.bin", "PASS"), word_tmpl("FontRed8x8.bin", "FAIL")


def count_word_matches_rgb(rgb: bytes, w: int, h: int, rows_tmpl: list[bytes]) -> int:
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


def decode_fb_text_single_font(fb: bytes, w: int, h: int, glyphs: dict[bytes, str]) -> list[str]:
    lines = []
    for row in range(h // 8):
        chars = []
        for col in range(w // 8):
            tile = bytearray()
            for y in range(8):
                off = ((row * 8 + y) * w + col * 8) * 4
                tile.extend(fb[off : off + 32])
            chars.append(glyphs.get(bytes(tile), " "))
        txt = "".join(chars).rstrip()
        if txt:
            lines.append(txt.strip())
    return lines


def decode_fb_text_pl(fb: bytes, w: int, h: int, glyphs: dict):
    rows = []
    green_pass = 0
    red_fail = 0
    fail_lines = []
    for row in range(h // 8):
        chars, tags = [], []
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
            for m in re.finditer(r"PASS", text):
                if "".join(tags[m.start() : m.end()]) == "GGGG":
                    green_pass += 1
            for m in re.finditer(r"FAIL", text):
                if "".join(tags[m.start() : m.end()]) == "RRRR":
                    red_fail += 1
                    fail_lines.append(f"row {row:02d}: {text}")
    return rows, green_pass, red_fail, fail_lines


def eval_pass_fail_vs_png(
    fb: bytes, w: int, h: int, pass_tmpl: list[bytes], fail_tmpl: list[bytes], ref_png: str | None
) -> tuple[bool, str]:
    rgb = fb_rgba_to_rgb(fb, w, h)
    gp = count_word_matches_rgb(rgb, w, h, pass_tmpl)
    rf = count_word_matches_rgb(rgb, w, h, fail_tmpl)
    ref_gp = None
    if ref_png and os.path.exists(ref_png):
        pw, ph, ref_rgb = decode_png_rgb(ref_png)
        if ph == h * 2 and pw == w:
            ds = bytearray(w * h * 3)
            for y in range(h):
                ds[y * w * 3 : (y + 1) * w * 3] = ref_rgb[y * 2 * w * 3 : (y * 2 + 1) * w * 3]
            ref_rgb = bytes(ds)
            ph = h
        ref_gp = count_word_matches_rgb(ref_rgb, pw, ph, pass_tmpl)
    if ref_gp is not None and ref_gp > 0:
        return (gp == ref_gp and rf == 0), f"PASS={gp}/{ref_gp} FAIL={rf}"
    return (gp > 0 and rf == 0), f"PASS={gp} FAIL={rf}"


def eval_fpu_matrix_vs_png(fb: bytes, w: int, h: int, ref_png: str | None) -> tuple[bool, str]:
    if not ref_png or not os.path.exists(ref_png):
        return False, "missing_ref_png"
    pw, ph, ref_rgb = decode_png_rgb(ref_png)
    yscale = 2 if (pw == w and ph == h * 2) else 1
    bad = 0
    for r in range(7):
        for c in range(7):
            x0, y0 = 88 + 72 * c, 32 + 16 * r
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
                bad += 1
    return (bad == 0), f"{49 - bad}/49 cells exact match"


def vi_source_rows(out: str, w: int, h: int, pw: int, ph: int) -> int | None:
    """Use live progressive VI dimensions only for a different display raster.

    VI horizontal units are pixels, vertical units are half-lines. The source
    steps have ten fractional bits. Reject subpixel offsets and fractional
    source sizes rather than silently dropping samples.
    https://n64brew.dev/wiki/Video_Interface
    """
    if pw == w and ph in (h, 2 * h):
        return h  # Native image or vertical line duplication.
    rows = re.findall(
        r"^VI_GEOMETRY ctrl=(\d+) width=(\d+) h_start=(\d+) v_start=(\d+) "
        r"x_scale=(\d+) y_scale=(\d+)$", out, re.M)
    if len(rows) != 1:
        return None
    ctrl, stride, hx, vy, xs, ys = map(int, rows[0])
    if ctrl & 0x43 != 3 or stride != w or not (0 < xs <= 0xFFF and 0 < ys <= 0xFFF):
        return None
    h_span = (hx & 0x3FF) - (hx >> 16)
    v_span = (vy & 0x3FF) - (vy >> 16)
    active_h, fraction = divmod(v_span * ys, 2048)
    if h_span * xs != w * 1024 or fraction or not (0 < active_h <= h):
        return None
    if pw < w or ph < active_h:
        return None
    if (pw, ph) in ((w, active_h), (h_span, 2 * h)):
        return active_h
    return None


def eval_pixel_vs_png(fb: bytes, w: int, h: int, ref_png: str | None,
                      out: str = "") -> tuple[bool, str]:
    if not ref_png or not os.path.exists(ref_png):
        return False, "missing_ref_png"
    if min(w, h) <= 0 or len(fb) != 4*w*h:
        raise ValueError("inconsistent framebuffer size")
    pw, ph, ref_rgb = decode_png_rgb(ref_png)
    if min(pw, ph) <= 0 or len(ref_rgb) != 3*pw*ph:
        raise ValueError("inconsistent reference size")
    active_h = vi_source_rows(out, w, h, pw, ph)
    if active_h is None:
        return False, f"dim_mismatch fb={w}x{h} ref={pw}x{ph}"
    # Project source pixels onto every reference pixel center. Never scale
    # down, search offsets, filter colors or discard a duplicated scanline.
    offsets = [4 * ((2 * x + 1) * w // (2 * pw)) for x in range(pw)]
    mismatches = 0
    for y in range(ph):
        fy = (2 * y + 1) * active_h // (2 * ph)
        base = fy * w * 4
        po = y * pw * 3
        for dx in offsets:
            fo = base + dx
            if fb[fo:fo + 3] != ref_rgb[po:po + 3]:
                mismatches += 1
            po += 3
    return mismatches == 0, (f"mismatched_pixels={mismatches}/{pw * ph} "
                             f"source={w}x{active_h} ref={pw}x{ph}")


# ---------------------------------------------------------------------------
# Worker-process execution for a single staged ROM
# ---------------------------------------------------------------------------
_FONT_CACHE: dict[str, object] = {}


def _get_single_font(path: str) -> dict[bytes, str]:
    if path not in _FONT_CACHE:
        _FONT_CACHE[path] = load_single_font(path)
    return _FONT_CACHE[path]  # type: ignore[return-value]


def _get_pl_fonts(font_dir: str):
    key = f"pl:{font_dir}"
    if key not in _FONT_CACHE:
        _FONT_CACHE[key] = load_peterlemon_fonts(font_dir)
    return _FONT_CACHE[key]


def systemtest_counts(output: str) -> dict[str, dict[str, int]]:
    """Require a single complete summary before a clean EMUX exit."""
    done = list(re.finditer(r"^NEMU64_DONE reason=(\S+)", output, re.M))
    finished = list(re.finditer(r"^Finished in [0-9]+(?:\.[0-9]+)?s\.\s*", output, re.M))
    if len(done) != 1 or done[0][1] != "emux_exit" or len(finished) != 1:
        return {}
    summary = output[finished[0].end():done[0].start()].split("Slowest tests:", 1)[0]
    counts = {}
    for line in summary.strip().splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(
            r"(Base|Timing|Cycle|CP0-hazards|Poorly-understood-quirk):\s+"
            r"Failed (\d+) of (\d+) tests \((\d+)% success rate\)", line.strip())
        if not match or match[1] in counts:
            return {}
        failures, total, percent = map(int, match.groups()[1:])
        if not 0 <= failures <= total or not total or percent > 100:
            return {}
        if percent != (total - failures) * 100 // total:
            return {}
        counts[match[1]] = {"failed": failures, "total": total}
    for flag, name in (("base", "Base"), ("cycle", "Cycle"),
                       ("timing", "Timing"), ("cp0-hazards", "CP0-hazards")):
        if re.search(rf"\b{flag}=1\b", output) and name not in counts:
            return {}
    return counts


def pi_dma_verdict(output: str, cycles: int) -> dict:
    """Require the pinned fixture's complete sequence and guest verdict."""
    lines = [line for line in output.splitlines() if line]
    starts = [i for i, line in enumerate(lines) if line == "PI_DMA_TEST -- Running test"]
    finishes = [i for i, line in enumerate(lines) if line == "Test finished"]
    exits = [i for i, line in enumerate(lines) if line.startswith("NEMU64_DONE ")]
    complete = (len(starts) == len(finishes) == len(exits) == 1
                and starts[0] < finishes[0] == len(lines) - 3
                and exits[0] == len(lines) - 1
                and lines[-1].startswith(f"NEMU64_DONE reason=budget steps={cycles} "))
    if not complete:
        return {"status": "ERROR", "detail": "missing or invalid PI DMA guest verdict or runner exit"}

    guest = lines[starts[0] + 1:finishes[0]]
    offsets = [line for line in guest if line.startswith("Offsets:")]
    expected = [f"Offsets: RAM=0x{offset:x}, ROM=0x0..." for offset in range(0x780, 0x800, 2)]
    failures = [line for line in lines if line.startswith("ERROR")]
    timing = sum(line.startswith("ERROR on timing of DMA") for line in failures)
    fatal = [line for line in lines if line.startswith("FATAL:")]
    cutoff = fatal == ["FATAL: Too many timing errors, disabling checks"]
    summary = lines[-2]
    if (offsets != expected
            or timing > 8 or cutoff != (timing == 8) or (fatal and not cutoff)
            or summary != (f"{len(failures)} failures" if failures else "SUCCESS")):
        return {"status": "ERROR", "detail": "invalid PI DMA offset sequence or inconsistent guest verdict"}

    measurements = []
    offset = ""
    for i, line in enumerate(guest):
        if line.startswith("Offsets:"):
            offset = line
        match = re.fullmatch(r"ERROR on timing of DMA of size (\d+)\.", line)
        if not match:
            continue
        observed = re.fullmatch(r"Found:\s+(\d+)", guest[i + 1]) if i + 1 < len(guest) else None
        reference = re.fullmatch(r"Expect: \[(\d+) \.\. (\d+)\]", guest[i + 2]) if i + 2 < len(guest) else None
        if not offset or not observed or not reference:
            return {"status": "ERROR", "detail": "incomplete PI DMA timing measurement"}
        measurements.append({
            "offsets": offset,
            "size_bytes": int(match[1]),
            "observed_count_ticks": int(observed[1]),
            "hardware_min_count_ticks": int(reference[1]),
            "hardware_max_count_ticks": int(reference[2]),
        })

    return {
        "status": "FAIL" if failures else "PASS",
        "detail": (f"offsets={len(offsets)} timing_failures={timing} "
                   f"other_failures={len(failures) - timing} timing_cutoff={int(cutoff)}"),
        "offset_blocks": len(offsets),
        "timing_failures": timing,
        "other_failures": len(failures) - timing,
        "timing_cutoff": cutoff,
        "timing_measurements": measurements,
        "fail_lines": failures[:12],
    }


def check_rsp_slice(out: str, benches: list[dict], pipeline: bool) -> str:
    """Verify completion independently of timing accuracy."""
    if "[slice:rsp] v2 is alive" not in out:
        return "Legacy or missing RSP protocol. Rebuild sysbench_rsp.z64 and regenerate the manifest."
    if len(benches) != 1 or benches[0].get("found_cop0", 0) <= 0:
        return "Missing RSP loop measurement"
    states = re.findall(r"^SP_STATUS: (\d+)$", out, re.M)
    clocks = re.findall(r"^DP_CLOCK:\s+(\d+) ->\s+(\d+) \(delta (\d+)\)$", out, re.M)
    if len(states) != 1 or len(clocks) != 1:
        return "Missing or duplicated RSP completion witness"
    status = int(states[0])
    start, end, delta = map(int, clocks[0])
    benches[0].update(sp_status=status, dp_start=start, dp_end=end, dp_delta=delta)
    # HALT and BROKE set, SINGLE_STEP clear. A halt alone can mean one step.
    if status & 0x23 != 3:
        return f"RSP did not complete with BREAK (SP_STATUS={status:#x})"
    if max(start, end) > 0xFFFFFF or (end - start) & 0xFFFFFF != delta:
        return "Inconsistent 24-bit DP clock samples"
    if pipeline and delta == 0:
        return "RSP pipeline clock did not advance"
    return ""


def within_percent(row, threshold):
    """Judge unrounded counts. A printed percentage alone cannot pass."""
    expected = row.get("expected", 0)
    if expected <= 0 or "found" not in row or row.get("unit") != row.get("found_unit"):
        return False
    diff = row["found"] - expected
    return (row.get("diff") == diff and "diff_pct" in row
            and abs(row["diff_pct"] - 100 * diff / expected) <= 0.1
            and abs(diff) * 100 < expected * threshold)


def capture_result(out, limit, pipeline, filtered=False, field=0):
    """Validate the rom_runner envelope before evaluating framebuffer bytes."""
    lines = out.splitlines()
    banners = [line for line in lines if line.startswith("RATTLEN64_PIPELINE")]
    if banners != (["RATTLEN64_PIPELINE enabled"] if pipeline else []) or (
            pipeline and lines[0] != banners[0]):
        raise ValueError("missing or ambiguous runner mode")
    if "ROM_ERROR" in out or sum(line.startswith("ROM_RESULT") for line in lines) != 1:
        raise ValueError("missing, failed or duplicate capture")
    result = re.fullmatch(
        r"ROM_RESULT boot_pc=0x[0-9a-fA-F]{8} final_pc=0x[0-9a-fA-F]{16} "
        r"steps=(\d+) halt=(budget|vi_loop|self_loop|vi_field) "
        r"vi_origin=0x([0-9a-fA-F]{8}) vi_width=\d+ fb_phys=0x([0-9a-fA-F]{6}) "
        r"fb_nonbg=\d+ r30=0x[0-9a-fA-F]{16}", lines[-1])
    if not result:
        raise ValueError("malformed capture termination")
    steps, halt = int(result[1]), result[2]
    if not 0 < steps <= limit or (halt == "budget" and steps != limit):
        raise ValueError("invalid capture step count")
    if (halt == "vi_field") != bool(field):
        raise ValueError("unexpected capture halt")
    diag = [line for line in lines if line.startswith("VI_DIAGNOSTIC")]
    if filtered:
        if len(diag) != 1:
            raise ValueError("missing or duplicate VI diagnostic")
        match = re.fullmatch(r"VI_DIAGNOSTIC requested=(\d+) actual=(\d+) rgba=true", diag[0])
        if not match or int(match[1]) != field or (field and int(match[2]) != field):
            raise ValueError("wrong VI field")
        if int(result[3], 16) & 0xffffff != int(result[4], 16):
            raise ValueError("VI origin differs from filtered capture address")
    elif field or diag:
        raise ValueError("unexpected VI diagnostic")
    return steps, halt, int(result[4], 16)


def n64_test_passed(out, lines, det):
    """Require the guest completion register, final loop and text to agree."""
    results = re.findall(r"^ROM_RESULT .+$", out, re.M)
    if len(results) != 1 or "halt=self_loop" not in results[0].split():
        return False
    words = re.findall(r"\br30=0x([0-9a-fA-F]{16})\b", results[0])
    expected = det["r30_pass_value"] & ((1 << 64) - 1)
    return (len(words) == 1 and int(words[0], 16) == expected
            and any(det["pass_text"] in line for line in lines)
            and not any(det["fail_prefix"] in line or "Actual" in line or "Expected" in line
                        for line in lines))


def run_one_test(task: dict) -> dict:
    t = task["test"]
    try:
        sha = sha256_or_none(t["rom_path"])
    except OSError:
        sha = None
    if not sha or sha != t.get("sha256"):
        return {"id": t["id"], "suite": t["suite"], "category": t["category"],
                "status": "ERROR", "detail": "unreadable ROM or manifest SHA-256 mismatch",
                "rom_sha256": sha, "elapsed_s": 0.0}
    detection = t["detection"]
    if detection.get("mechanism") == "isviewer_pi_dma" and sha != PI_DMA_SHA256:
        return {"id": t["id"], "suite": t["suite"], "category": t["category"],
                "status": "ERROR", "detail": "ROM does not match pinned PI DMA fixture",
                "rom_sha256": sha, "elapsed_s": 0.0}
    if detection.get("ref_png_sha256"):
        try:
            ref = sha256_or_none(detection["ref_png"])
        except OSError:
            ref = None
        if ref != detection["ref_png_sha256"]:
            return {"id": t["id"], "suite": t["suite"], "category": t["category"],
                    "status": "ERROR", "detail": "reference PNG changed since staging",
                    "rom_sha256": sha, "elapsed_s": 0.0}
    digests = {}
    try:
        result = execute_test(task, digests)
    except (OSError, ValueError, zlib.error, struct.error) as exc:
        result = {"id": t["id"], "suite": t["suite"], "category": t["category"],
                  "status": "ERROR", "detail": str(exc), "elapsed_s": 0.0}
    if detection.get("ref_png_sha256"):
        result["ref_png_sha256"] = detection["ref_png_sha256"]
    result.update(digests)
    result["rom_sha256"] = sha
    return result


def capture_stdout(proc, digests):
    """Hash raw output before the text parser normalizes newlines."""
    digests["stdout_sha256"] = hashlib.sha256(proc.stdout).hexdigest()
    return proc.stdout.decode().replace("\r\n", "\n").replace("\r", "\n")


def execute_test(task: dict, digests: dict) -> dict:
    t = task["test"]
    runner_bin = task["runner_bin"]
    runner_mode = task["runner_mode"]
    cycles = task["cycles"]
    timeout_s = task["timeout"]
    strict_timing = task["strict_timing"]
    pipeline = task.get("pipeline", False)
    flags = ["--pipeline"] if pipeline else []

    det = t["detection"]
    mech = det["mechanism"]
    rom_path = t["rom_path"]
    t0 = time.monotonic()

    if mech == "isviewer_pi_dma" and runner_mode != "nemu64_runner":
        return {"id": t["id"], "suite": t["suite"], "category": t["category"],
                "status": "ERROR", "detail": "PI DMA fixture requires nemu64_runner", "elapsed_s": 0.0}

    if not os.path.exists(rom_path):
        return {
            "id": t["id"],
            "suite": t["suite"],
            "category": t["category"],
            "status": "ERROR",
            "detail": f"missing_rom={rom_path}",
            "elapsed_s": 0.0,
        }

    # --- IS-Viewer / EMUX runners (`nemu64-test`, `n64-systembench`) ---
    if runner_mode == "nemu64_runner":
        try:
            proc = subprocess.run(
                [runner_bin, rom_path, str(cycles), *flags],
                capture_output=True,
                timeout=timeout_s,
            )
            elapsed = round(time.monotonic() - t0, 3)
            out = capture_stdout(proc, digests)
        except subprocess.TimeoutExpired:
            return {
                "id": t["id"],
                "suite": t["suite"],
                "category": t["category"],
                "status": "TIMEOUT",
                "detail": f"timeout>{timeout_s}s",
                "elapsed_s": round(time.monotonic() - t0, 3),
            }

        if out.startswith("RATTLEN64_PIPELINE enabled\n") != pipeline:
            return {"id": t["id"], "suite": t["suite"], "category": t["category"],
                    "status": "ERROR", "detail": "runner timing mode mismatch", "elapsed_s": elapsed}
        if proc.returncode or "NEMU64_ERROR" in out or "Exception storm detected" in out:
            return {
                "id": t["id"], "suite": t["suite"], "category": t["category"],
                "status": "ERROR", "detail": f"runner error (exit {proc.returncode})",
                "elapsed_s": elapsed, "tail": (proc.stderr.decode(errors="replace") or out)[-1024:],
            }

        if mech == "isviewer_pi_dma":
            return {"id": t["id"], "suite": t["suite"], "category": t["category"],
                    "elapsed_s": elapsed, "tail": "\n".join(out.splitlines()[-8:]),
                    **pi_dma_verdict(out, cycles)}

        if mech == "isviewer_systembench":
            done_seen = det.get("done_marker", "Benchmarks done") in out
            exits = re.findall(r"^NEMU64_DONE .*", out, re.M)
            emux_exit = len(exits) == 1 and exits[0].startswith("NEMU64_DONE reason=emux_exit ")
            no_exc = emux_exit and "epc=0xFFFFFFFFFFFFFFFF" in exits[0].split()
            benches = []
            cur = None
            for line in out.splitlines():
                m_hdr = re.match(r"^\*\*\*\s+(.+?)\s+\[(\d+)\]", line.strip())
                if m_hdr:
                    cur = {"name": m_hdr.group(1), "qty": int(m_hdr.group(2))}
                    benches.append(cur)
                    continue
                if cur is not None:
                    m_exp = re.match(r"^Expected:\s+(\d+)\s+(\w+)\s+cycles", line.strip())
                    if m_exp:
                        cur["expected"] = int(m_exp.group(1))
                        cur["unit"] = m_exp.group(2)
                    m_fnd = re.match(r"^Found:\s+(\d+)\s+(\w+)\s+cycles", line.strip())
                    if m_fnd:
                        cur["found_unit"] = m_fnd.group(2)
                        cur["found"] = int(m_fnd.group(1))
                    m_dif = re.match(r"^Diff:\s+([+-]?\d+)\s+\(([+-]?[\d.]+)%\)", line.strip())
                    if m_dif:
                        cur["diff"] = int(m_dif.group(1))
                        cur["diff_pct"] = float(m_dif.group(2))
                    m_rsp = re.match(r"^RSP loop:\s+(\d+)\s+COP0 cycles", line.strip())
                    if m_rsp:
                        cur["found_cop0"] = int(m_rsp.group(1))
            if t["category"] == "rsp":
                error = check_rsp_slice(out, benches, pipeline)
                if error:
                    return {
                        "id": t["id"], "suite": t["suite"], "category": t["category"],
                        "status": "ERROR", "detail": error, "elapsed_s": elapsed,
                        "benchmarks": benches, "tail": out[-1024:],
                    }
            within_30 = sum(1 for b in benches if within_percent(b, 30))
            within_10 = sum(1 for b in benches if within_percent(b, 10))
            expected_n = t.get("expected_benchmarks", 1)
            functional_ok = done_seen and emux_exit and no_exc and len(benches) == expected_n
            missing_reference = sum("expected" not in row for row in benches)
            if strict_timing:
                ok = functional_ok and (within_30 == len(benches))
            else:
                ok = functional_ok
            detail = (
                f"benches={len(benches)}/{expected_n} done={int(done_seen)} "
                f"emux_exit={int(emux_exit)} no_exc={int(no_exc)} "
                f"within10%={within_10} within30%={within_30} missing_reference={missing_reference}"
            )
            return {
                "id": t["id"],
                "suite": t["suite"],
                "category": t["category"],
                "status": "PASS" if ok else "FAIL",
                "detail": detail,
                "elapsed_s": elapsed,
                "benchmarks": benches,
                "tail": "\n".join(out.splitlines()[-6:]),
            }

        # nemu64-test (`n64-systemtest v3.0.0`)
        counts = systemtest_counts(out)
        failures = re.findall(r"^Test .+? failed(?: with exception)?:.*$", out, re.M)
        ok = bool(counts) and not failures and all(c["failed"] == 0 for c in counts.values())
        detail = ", ".join(f"{name} failed {c['failed']}/{c['total']}" for name, c in counts.items())
        return {
            "id": t["id"],
            "suite": t["suite"],
            "category": t["category"],
            "status": "PASS" if ok else "FAIL",
            "detail": detail or "missing or invalid systemtest summary or EMUX exit",
            "elapsed_s": elapsed,
            "counts": counts,
            "fail_lines": failures[:12],
            "tail": "\n".join(out.splitlines()[-8:]),
        }

    # --- Framebuffer runner (`rom_runner`: n64-tests, peterlemon, peterlemon_extra) ---
    if mech == "framebuffer_ref_png":
        flags.append("--vi-filter")
    w = det.get("width", 640)
    h = det.get("height", 480)
    with tempfile.NamedTemporaryFile(prefix="ext_fb_", suffix=".rgba", delete=False) as tf:
        fb_path = tf.name
    try:
        try:
            proc = subprocess.run(
                [runner_bin, rom_path, str(cycles), fb_path, str(w), str(h), *flags],
                capture_output=True,
                timeout=timeout_s,
            )
            elapsed = round(time.monotonic() - t0, 3)
            out = capture_stdout(proc, digests).strip()
        except subprocess.TimeoutExpired:
            return {
                "id": t["id"],
                "suite": t["suite"],
                "category": t["category"],
                "status": "TIMEOUT",
                "detail": f"timeout>{timeout_s}s",
                "elapsed_s": round(time.monotonic() - t0, 3),
            }

        if proc.returncode or out.startswith("RATTLEN64_PIPELINE enabled\n") != pipeline:
            return {"id": t["id"], "suite": t["suite"], "category": t["category"],
                    "status": "ERROR", "detail": "runner failed or timing mode mismatch",
                    "elapsed_s": elapsed, "tail": (proc.stderr.decode(errors="replace") or out)[-1024:]}
        capture_result(out, cycles, pipeline, mech == "framebuffer_ref_png")
        fb = Path(fb_path).read_bytes() if os.path.exists(fb_path) else b""
        digests["frame_sha256"] = hashlib.sha256(fb).hexdigest()
    finally:
        if os.path.exists(fb_path):
            os.remove(fb_path)

    if len(fb) != w * h * 4:
        return {
            "id": t["id"],
            "suite": t["suite"],
            "category": t["category"],
            "status": "FAIL",
            "detail": f"no_fb len={len(fb)} ({out})",
            "elapsed_s": elapsed,
        }

    fb_crc32 = f"0x{zlib.crc32(fb) & 0xFFFFFFFF:08X}"

    if mech == "n64_tests_framebuffer_and_r30":
        glyphs = _get_single_font(det["font_file"])
        lines = decode_fb_text_single_font(fb, w, h, glyphs)
        joined = " | ".join(lines)
        pass_text = det.get("pass_text", "Passed all tests!")
        fail_prefix = det.get("fail_prefix", "Failed test 0x")
        if n64_test_passed(out, lines, det):
            return {
                "id": t["id"],
                "suite": t["suite"],
                "category": t["category"],
                "status": "PASS",
                "detail": f"{pass_text} ({out})",
                "fb_crc32": fb_crc32,
                "elapsed_s": elapsed,
            }
        fail_lines = [ln for ln in lines if fail_prefix in ln or "Actual" in ln or "Expected" in ln]
        return {
            "id": t["id"],
            "suite": t["suite"],
            "category": t["category"],
            "status": "FAIL",
            "detail": f"text='{joined[:140]}' ({out})",
            "fb_crc32": fb_crc32,
            "fail_lines": fail_lines or lines[:6],
            "elapsed_s": elapsed,
        }

    # PeterLemon-N64 (core & extra)
    ref_png = det.get("ref_png")
    if mech == "framebuffer_fpu_matrix":
        ok, detail = eval_fpu_matrix_vs_png(fb, w, h, ref_png)
    elif mech == "framebuffer_ref_png":
        ok, detail = eval_pixel_vs_png(fb, w, h, ref_png, out)
    elif mech == "framebuffer_visual_nonbg":
        nonbg = sum(
            1
            for p in range(0, len(fb), 4)
            if fb[p : p + 4] not in (b"\x00\x00\x00\x00", b"\x00\x00\x00\xff")
        )
        if nonbg > 0 and nonbg * 2 >= w * h:
            ok, detail = True, f"visual rendered (nonbg={nonbg}/{w * h})"
        else:
            ok, detail = False, f"incomplete visual nonbg={nonbg}/{w * h} ({out})"
    else:
        glyphs, _, pass_tmpl, fail_tmpl = _get_pl_fonts(det["font_dir"])
        if mech == "framebuffer_text_rows":
            rows, _, _, _ = decode_fb_text_pl(fb, w, h, glyphs)
            ok = len(rows) >= 5
            detail = f"rendered {len(rows)} rows"
        elif mech == "framebuffer_pass_fail_vs_png":
            ok, detail = eval_pass_fail_vs_png(fb, w, h, pass_tmpl, fail_tmpl, ref_png)
        else:
            rows, gp, rf, fl = decode_fb_text_pl(fb, w, h, glyphs)
            if gp == 0 and rf == 0:
                ok, detail = eval_pass_fail_vs_png(fb, w, h, pass_tmpl, fail_tmpl, ref_png)
            elif gp > 0 and rf == 0:
                ok, detail = True, f"PASS={gp} FAIL=0"
            else:
                ok, detail = False, f"PASS={gp} FAIL={rf}"

    observations = {}
    if t["sha256"] in TIMING_IMAGES:
        try:
            rows = timing_counts(fb, Path(rom_path).with_name("FontBlack8x8.bin"), t["sha256"])
            matched = sum(r["delta"] == 0 for r in rows)
            observations["timing_counts"] = rows
            detail += f" exact_counts={matched}/{len(rows)}"
            ok = ok and matched == len(rows) and "halt=vi_loop" in out.split()
        except (OSError, ValueError) as exc:
            ok, detail = False, f"invalid timing count capture ({exc})"

    return {
        **observations,
        "id": t["id"],
        "suite": t["suite"],
        "category": t["category"],
        "status": "PASS" if ok else "FAIL",
        "detail": detail,
        "fb_crc32": fb_crc32,
        "runner": out,
        "elapsed_s": elapsed,
    }


def sha256_or_none(path: str) -> str | None:
    p = Path(path)
    if not p.exists():
        return None
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def step_budget(test: dict, pipeline: bool, override: int) -> int:
    """Preserve explicit limits and the default for older manifests."""
    if override > 0:
        return override
    if pipeline and "pipeline_cycles" in test:
        return test["pipeline_cycles"]
    return test.get("default_cycles", 20_000_000)


def require_inventory(tasks, path, pipeline):
    """Check the selected set and budgets without trusting recorded verdicts."""
    limit = "pipeline_limit" if pipeline else "default_limit"
    with Path(path).open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    by_id = {r["id"]: r for r in rows}
    actual = {t["test"]["id"]: t for t in tasks}
    if not by_id or len(by_id) != len(rows) or len(actual) != len(tasks):
        raise ValueError("empty inventory or duplicate image identifier")
    if by_id.keys() != actual.keys():
        raise ValueError(f"missing={sorted(by_id.keys() - actual.keys())} "
                         f"extra={sorted(actual.keys() - by_id.keys())}")
    for name, task in actual.items():
        row = by_id[name]
        test = task["test"]
        det = test["detection"]
        if (test["sha256"] != row["sha256"] or task["cycles"] != int(row[limit])
                or det["mechanism"] != row["check"]
                or det.get("ref_png_sha256", "") != row["png_sha256"]):
            raise ValueError(f"input, detection method or step limit changed for {name}")


def main() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--manifest",
        default=str(Path(__file__).resolve().parent / "suite_manifest.json"),
        help="Path to suite_manifest.json",
    )
    ap.add_argument(
        "--runner",
        default="",
        help="Single rattlen64 runner binary (overrides --rom-runner / --nemu-runner for all selected tests)",
    )
    ap.add_argument(
        "--runner-mode",
        choices=["auto", "rom_runner", "nemu64_runner"],
        default="auto",
        help="CLI protocol of --runner when explicitly provided",
    )
    ap.add_argument(
        "--rom-runner",
        default=str(repo_root / "tools" / "rom_runner" / "target" / "release" / "rom_runner"),
        help="Framebuffer runner binary for PeterLemon & n64-tests",
    )
    ap.add_argument(
        "--nemu-runner",
        default=str(repo_root / "tools" / "nemu64_runner" / "target" / "release" / "nemu64_runner"),
        help="IS-Viewer / EMUX runner binary for nemu64-test & n64-systembench",
    )
    ap.add_argument(
        "--suite",
        default="n64-tests,n64-systembench",
        help="Comma-separated suites: all, core, peterlemon, peterlemon_extra, nemu64, n64-tests, n64-tests-simpleboot, n64-systembench, rasky-pi-dma",
    )
    ap.add_argument("--filter", default="", help="Substring filter on test id or category")
    ap.add_argument(
        "--workers",
        type=int,
        default=min(32, os.cpu_count() or 8),
        help="Number of ProcessPoolExecutor workers (default: min(32, cpu_count))",
    )
    ap.add_argument("--cycles", type=int, default=0, help="Override step budget for all tests (0 = manifest default)")
    ap.add_argument("--timeout", type=int, default=240, help="Per-ROM timeout in seconds")
    ap.add_argument(
        "--strict-timing",
        action="store_true",
        help="For n64-systembench, require all benchmarks within +/-30%% of real N64 cycle counts to PASS",
    )
    ap.add_argument("--json-out", default="", help="Write structured JSON report to this path")
    ap.add_argument("--pipeline", action="store_true", help="Use experimental PClock timing")
    ap.add_argument("--require-inventory", help="CSV of exact image IDs, hashes, checks and step limits")
    args = ap.parse_args()

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    raw_suites = [s.strip() for s in args.suite.split(",") if s.strip()]
    selected_suites: set[str] = set()
    for s in raw_suites:
        if s == "all":
            selected_suites.update(t["suite"] for t in manifest["tests"])
        elif s == "core":
            selected_suites.update(["peterlemon", "nemu64", "n64-tests", "n64-systembench"])
        else:
            selected_suites.add(s)

    tasks = []
    for t in manifest["tests"]:
        if t["suite"] not in selected_suites:
            continue
        if args.filter and (
            args.filter.lower() not in t["id"].lower()
            and args.filter.lower() not in t["category"].lower()
        ):
            continue
        rec_mode = t.get("recommended_runner", "rom_runner")
        if args.runner:
            rbin = args.runner
            if args.runner_mode != "auto":
                rmode = args.runner_mode
            else:
                rmode = "nemu64_runner" if "nemu64" in os.path.basename(rbin) else rec_mode
        else:
            rmode = rec_mode
            rbin = args.nemu_runner if rmode == "nemu64_runner" else args.rom_runner

        tasks.append({
            "test": t,
            "runner_bin": rbin,
            "runner_mode": rmode,
            "cycles": step_budget(t, args.pipeline, args.cycles),
            "timeout": args.timeout,
            "pipeline": args.pipeline,
            "strict_timing": args.strict_timing,
        })

    if not tasks:
        raise SystemExit(f"No tests matched suites={sorted(selected_suites)} filter={args.filter!r}")

    if args.require_inventory:
        try:
            require_inventory(tasks, args.require_inventory, args.pipeline)
        except (OSError, KeyError, ValueError) as exc:
            ap.error(f"inventory mismatch: {exc}")

    wall_t0 = time.monotonic()
    results = []
    workers = max(1, min(args.workers, len(tasks)))
    print(
        f"Running {len(tasks)} tests across suites={sorted(selected_suites)} "
        f"with {workers} workers...",
        flush=True,
    )

    with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as pool:
        for task, res in zip(tasks, pool.map(run_one_test, tasks)):
            res["step_budget"] = task["cycles"]
            results.append(res)
            mark = "PASS" if res["status"] == "PASS" else res["status"]
            print(
                f"[{mark:7s}] {res['elapsed_s']:6.2f}s  {res['id']:42s}  {res['detail']}",
                flush=True,
            )

    wall_s = round(time.monotonic() - wall_t0, 3)
    by_suite: dict[str, dict[str, int]] = defaultdict(lambda: {"pass": 0, "fail": 0, "total": 0})
    for r in results:
        s = by_suite[r["suite"]]
        s["total"] += 1
        if r["status"] == "PASS":
            s["pass"] += 1
        else:
            s["fail"] += 1

    tot_p = sum(s["pass"] for s in by_suite.values())
    tot_f = sum(s["fail"] for s in by_suite.values())
    tot_n = sum(s["total"] for s in by_suite.values())

    statuses = Counter(r["status"] for r in results)
    print("\n=== EXTERNAL SUITES SUMMARY ===")
    for sname in sorted(by_suite):
        s = by_suite[sname]
        pct = (100.0 * s["pass"] / s["total"]) if s["total"] else 0.0
        print(f"  {sname:22s}: {s['pass']:3d}/{s['total']:3d} PASS ({pct:5.1f}%)")
    detail = ", ".join(f"{statuses[k]} {k}" for k in sorted(statuses) if k != "PASS")
    print(f"  {'TOTAL':22s}: {tot_p:3d}/{tot_n:3d} PASS ({detail or '0 FAIL'}) in {wall_s:.2f}s")

    report = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "manifest": args.manifest,
        "manifest_sha256": sha256_or_none(args.manifest),
        "inventory_sha256": sha256_or_none(args.require_inventory) if args.require_inventory else None,
        "suites_requested": sorted(selected_suites),
        "workers": workers,
        "pipeline": args.pipeline,
        "strict_timing": args.strict_timing,
        "rom_runner": args.runner or args.rom_runner,
        "nemu_runner": args.runner or args.nemu_runner,
        "rom_runner_sha256": sha256_or_none(args.runner or args.rom_runner),
        "nemu_runner_sha256": sha256_or_none(args.runner or args.nemu_runner),
        "wall_seconds": wall_s,
        "total": tot_n,
        "total_pass": tot_p,
        "total_fail": tot_f,
        "status_counts": dict(statuses),
        "summary_by_suite": dict(by_suite),
        "results": results,
    }

    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote JSON report: {args.json_out}")

    sys.exit(0 if tot_f == 0 else 1)


if __name__ == "__main__":
    main()
