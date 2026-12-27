"""Decode all guest address, size and RDRAM register digits without a visual tolerance."""

import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "external_suites"))
from rdram_control import ORIGINAL, REFERENCE
from run_external_suites import decode_png_rgb, fb_rgba_to_rgb, sha256_or_none

W, H = 320, 240
ROWS = [(136, 24, 8), (216, 24, 2), (216, 40, 2)]
ROWS += [(x, y, 8) for y in range(72, 217, 16) for x in (136, 216)]
PINNED = {
    "RDRAMTest.N64": ORIGINAL,
    "RDRAMTest.png": REFERENCE,
    "FontGreen8x8.bin": "106ae10006eb5f5b63cfd7118731cc826f31c3d452a8cfc958956d1489c7d8ce",
    "FontBlack8x8.bin": "ffe17229abdb8352297c4f8a71a8bc623cb8eef7ab60f5e9fe03f384eb2c7fcf",
}


def inputs(folder):
    for name, digest in PINNED.items():
        if sha256_or_none(folder / name) != digest:
            raise ValueError("unrecognized " + name)
    glyphs = {}
    for color, x in [("Black", 136), ("Green", 216)]:
        data = (folder / f"Font{color}8x8.bin").read_bytes()
        glyphs[x] = {
            fb_rgba_to_rgb(data[ord(c) * 256 : (ord(c) + 1) * 256], 8, 8): c
            for c in "0123456789ABCDEF"
        }
        if len(glyphs[x]) != 16:
            raise ValueError("ambiguous glyph")
    w, h, png = decode_png_rgb(folder / "RDRAMTest.png")
    if (w, h) != (W, H):
        raise ValueError("reference dimensions changed")
    return glyphs, png


def decode(rgb, glyphs):
    if len(rgb) != W * H * 3:
        raise ValueError("incomplete RGB")
    result = []
    for x, y, n in ROWS:
        digits = []
        for col in range(x, x + n * 8, 8):
            i = 3 * (y * W + col)
            tile = b"".join(rgb[i + 3 * r * W : i + 3 * r * W + 24] for r in range(8))
            if tile not in glyphs[x]:
                raise ValueError(f"unrecognized tile at {col},{y}")
            digits.append(glyphs[x][tile])
        result.append("".join(digits))
    return result


def differences(a, b):
    if len(a) != len(b) or len(a) != 3 * W * H:
        raise ValueError("incomplete frames")
    counts = Counter()
    for i in range(W * H):
        if a[3 * i : 3 * i + 3] != b[3 * i : 3 * i + 3]:
            y, x = divmod(i, W)
            counts[f"{x // 8 * 8},{y // 8 * 8}"] += 1
    return dict(counts)
