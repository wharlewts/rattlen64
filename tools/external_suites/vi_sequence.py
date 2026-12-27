"""Check VI counter transitions and DMA scroll wrap at predetermined fields.

Diagnostic only. The regular suite still captures at its original step limit.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import tempfile

from run_external_suites import decode_png_rgb, sha256_or_none

IRQ = "e03a2c0a2fe60eec8fb4604eebb48f5844f4dfde44d9da065738022e8b000807"
DMA16 = "20e93f34823173c85c794f2331a0c4d3c0f6d22d03d12d2bab36e12ddadde2a1"
DMA32 = "f047c6ab8575930c3321840eb016f171567936eceb27322a651ec57712d6e494"
IRQ_PNG = "0d9b1dd6aa3cf0a779f98a52ce098b9833fdb9d0e6d1f4185fc6531e9bafd7aa"
DMA_PNG = "3d398b7a27321bc875ffe5c5064f92c1338b579e75be0585cb94e5ea097cfb26"
WIDTH, HEIGHT = 320, 240
LIMIT = 800_000_000


def rgb(frame):
    pixels = bytearray(frame)
    del pixels[3::4]
    return bytes(pixels)


def expand16(data):
    result = bytearray()
    for i in range(0, len(data), 2):
        word = int.from_bytes(data[i:i+2], "big")
        for shift in (11, 6, 1):
            val = word >> shift & 31
            result.append((val << 3) | (val >> 2))
        result.append(255 if word & 1 else 0)
    return bytes(result)


def interrupt_image(ref, font, count):
    # The guest's PrintValue draws eight hex digits at (200, 40).
    image = bytearray(ref)
    for column, digit in enumerate(f"{count:08X}"):
        start = ord(digit) * 256
        glyph = rgb(font[start:start+256])
        for y in range(8):
            i = 3 * (WIDTH * (40 + y) + 200 + 8 * column)
            image[i:i+24] = glyph[24*y:24*y+24]
    return bytes(image)


def load_cases(t):
    digest = t["sha256"]
    path = Path(t["rom_path"])
    png = t["detection"]["ref_png"]
    expected = IRQ_PNG if digest == IRQ else DMA_PNG
    if sha256_or_none(path) != digest or sha256_or_none(png) != expected:
        raise ValueError("input digest mismatch")
    rom = path.read_bytes()
    w, h, ref = decode_png_rgb(png)
    if (w, h) != (WIDTH, HEIGHT):
        raise ValueError("wrong reference dimensions")
    if digest == IRQ:
        font = rom[38212:38212+32768]
        if interrupt_image(ref, font, 8) != ref:
            raise ValueError("expected reference counter 8")
        for field in (59, 60, 479, 480, 481):
            yield field, 0, interrupt_image(ref, font, field // 60), ref
    else:
        bpp = 2 if digest == DMA16 else 4
        # Both images contain 480 rows, beginning at the same cart offset.
        data = rom[4400:4400+WIDTH*480*bpp]
        source = expand16(data) if bpp == 2 else data
        if digest == DMA32 and rgb(source[:WIDTH*HEIGHT*4]) != ref:
            raise ValueError("expected reference at the start of the DMA source")
        for field in (239, 240, 241, 242):
            row = (field - 1) % HEIGHT
            view = source[row*WIDTH*4:(row+HEIGHT)*WIDTH*4]
            yield field, row*WIDTH*bpp, view, ref


def check_capture(out, frame, field, offset):
    diag = re.findall(r"^VI_DIAGNOSTIC requested=(\d+) actual=(\d+) rgba=true$", out, re.M)
    result = re.findall(r"^ROM_RESULT .*? steps=(\d+) halt=vi_field .*? fb_phys=(0x[\da-fA-F]+) ", out, re.M)
    if (not out.startswith("RATTLEN64_PIPELINE enabled\n")
            or diag != [(str(field), str(field))] or len(result) != 1
            or not 0 < int(result[0][0]) <= LIMIT or len(frame) != WIDTH*HEIGHT*4):
        raise ValueError("wrong field, step count, frame length or runner mode")
    if int(result[0][1], 16) != 0x100000 + offset:
        raise ValueError("unexpected VI origin")
    return int(result[0][0])


def run(job):
    runner, t, field, offset, expected, ref = job
    with tempfile.TemporaryDirectory() as tmp:
        frame = Path(tmp) / "frame.rgba"
        cmd = [runner, t["rom_path"], str(LIMIT), frame, str(WIDTH), str(HEIGHT),
               "--pipeline", "--vi-field", str(field), "--vi-filter"]
        out = subprocess.check_output(cmd, text=True, timeout=300)
        raw = frame.read_bytes()
    steps = check_capture(out, raw, field, offset)
    pixels = rgb(raw)
    mismatch = sum(pixels[i:i+3] != ref[i:i+3] for i in range(0, len(ref), 3))
    actual = pixels if t["sha256"] == IRQ else raw
    return dict(id=t["id"], sha256=t["sha256"], field=field, steps=steps,
                origin=0x100000+offset, png_mismatch=mismatch, sequence_match=actual == expected)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--runner", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    required = {IRQ, DMA16, DMA32}
    tests = [t for t in json.loads(args.manifest.read_text())["tests"] if t["sha256"] in required]
    if len(tests) != 3 or {t["sha256"] for t in tests} != required:
        ap.error("need all three unique pinned images")
    jobs = [(args.runner.resolve(), t, *case) for t in tests for case in load_cases(t)]
    with ThreadPoolExecutor(args.workers) as pool:
        rows = list(pool.map(run, jobs))
    print(json.dumps(dict(domain="I_boot", timing="UNPINNED", max_steps=LIMIT,
                          runner_sha256=sha256_or_none(args.runner), results=rows), indent=2))
    raise SystemExit(int(not all(r["sequence_match"] for r in rows)))


if __name__ == "__main__":
    main()
