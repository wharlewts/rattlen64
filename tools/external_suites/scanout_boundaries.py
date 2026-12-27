"""Independent XBUS geometry and held-out field controls. Does not rescore the suite."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import tempfile

from display_control import active_rows, differences
from run_external_suites import capture_result, decode_png_rgb, sha256_or_none
from vi_sequence import (DMA16, DMA32, HEIGHT, IRQ, LIMIT, WIDTH, expand16,
                         interrupt_image, load_cases, rgb, run)

XBUS = "0fcb2369d0a66610ca258ba51cbcc060f24b92f80c9cddf4581a317a82e24869"
XBUS_PNG = "9b096e71234f72af9ee3172e95f914e384bdbf2fe6894e9e68a7b4f4d084f32f"


def rectangles():
    """The nearer primitive at depth 50 wins both overlapping rectangles."""
    data = bytearray()
    for y in range(HEIGHT):
        for x in range(WIDTH):
            bar = 16 <= y < 224 and (72 <= x < 88 or 232 <= x < 248)
            red = 32 <= y < 144 and (16 <= x < 144 or 176 <= x < 304)
            if bar and (not red or x >= 160):
                data.extend((255, 255, 255))
            else:
                data.extend((255 if red else 0, 0, 0))
    return bytes(data)


def xbus(runner, test, pipeline):
    png = test['detection']['ref_png']
    path = Path(test['rom_path'])
    if sha256_or_none(path) != XBUS or sha256_or_none(png) != XBUS_PNG:
        raise ValueError('XBUS inputs changed')
    w, h, ref = decode_png_rgb(png)
    if (w, h) != (WIDTH, HEIGHT):
        raise ValueError('XBUS dimensions changed')
    expected = rectangles()
    rows = []
    limit = 20_000_000
    with tempfile.TemporaryDirectory() as tmp:
        for filtered in (False, True):
            frame = Path(tmp) / 'out'
            cmd = [runner, path, str(limit), frame, str(w), str(h)]
            if pipeline:
                cmd.append('--pipeline')
            cmd.append("--vi-filter" if filtered else "--vi-rgba")
            out = subprocess.check_output(cmd, text=True, timeout=180)
            steps, _, address = capture_result(out, limit, pipeline, True)
            data = frame.read_bytes()
            active = active_rows(out, w, h)
            if address != 0x100000 or rgb(data) != expected:
                raise ValueError('XBUS depth or geometry differs')
            stats = differences(data, ref, w, h, active)
            first = next((i for i in range(w*h)
                          if expected[3*i:3*i+3] != ref[3*i:3*i+3]), None)
            rows.append(dict(steps=steps, filtered=filtered, pipeline=pipeline,
                             first=None if first is None else [first % w, first // w],
                             frame=sha256_or_none(frame), **stats))
    return rows


def extra_cases(t):
    # Reuse the pinned input checks, then compare distinct adjacent fields.
    _, _, _, ref = next(load_cases(t))
    rom = Path(t['rom_path']).read_bytes()
    if t['sha256'] == IRQ:
        for f in (119, 120, 121):
            yield f, 0, interrupt_image(ref, rom[38212:70980], f // 60), ref
    else:
        bpp = 2 if t['sha256'] == DMA16 else 4
        for f, y in [(238, 237), (243, 2)]:
            offset = WIDTH*y*bpp
            start = 4400 + offset
            data = rom[start:start+WIDTH*HEIGHT*bpp]
            yield f, offset, expand16(data) if bpp == 2 else data, ref


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument('manifest', type=Path)
    arg.add_argument('runner', type=Path)
    args = arg.parse_args()
    runner = args.runner.resolve()
    keys = {IRQ, DMA16, DMA32, XBUS}
    tests = [t for t in json.loads(args.manifest.read_text())['tests'] if t['sha256'] in keys]
    if len(tests) != 4 or {t['sha256'] for t in tests} != keys:
        raise ValueError('missing or duplicate input')
    target = next(t for t in tests if t['sha256'] == XBUS)
    static = xbus(runner, target, False) + xbus(runner, target, True)
    jobs = [(runner, t, *case) for t in tests if t != target for case in extra_cases(t)]
    with ThreadPoolExecutor(3) as pool:
        motion = list(pool.map(run, jobs))
    print(json.dumps(dict(runner=sha256_or_none(runner), xbus=static,
                          field_bound=LIMIT, fields=motion), indent=2))
    return int(not all(r['sequence_match'] for r in motion))


if __name__ == '__main__':
    raise SystemExit(main())
