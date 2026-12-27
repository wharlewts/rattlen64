"""Compare external renderer outputs with measured masks and pinned VI inputs."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'external_suites'))
from coverage_control import FILES, H, W
from coverage_patterns import pattern, reference
from run_external_suites import decode_png_rgb, sha256_or_none
from vi_sequence import rgb

ALL = (1 << 64) - 1
BLUE = 0xffe0
LOW = 0xffffffffff00
ENGINES = ('angry', 'parallel')


def observations():
    # Normalized to the adapter order. Masks use bit 8*y+x.
    yield from [(LOW, BLUE), (LOW, BLUE), (ALL ^ 255, BLUE), (0, BLUE)]
    for color in (0xffff00e0, 0x00ff00e0, 0xe0):
        yield ALL ^ 255, color
    for q in range(4):
        yield (ALL ^ 255 if q else ALL), BLUE
        yield (ALL if q else ALL >> 8), BLUE
        yield (0xfefefefefefefefe if q else ALL), BLUE
        yield (ALL if q else 0x7f7f7f7f7f7f7f7f), BLUE
    for i in range(6):
        yield (0x80800000 if i == 1 else 0), BLUE
        yield (0x80808000 if i < 5 else 0), BLUE


def triangles(log):
    rows = [line.split() for line in log.splitlines() if line.startswith('TRI ')]
    expected = list(observations())
    if len(rows) != 2 * len(expected):
        raise ValueError('missing triangle')
    result = []
    for i, (mask, color) in enumerate(expected):
        left, right = rows[2*i:2*i+2]
        if left[:9] != right[:9] or (left[9], right[9]) != ENGINES:
            raise ValueError('unpaired commands')
        predicted = [color if mask & (1 << j) else 0 for j in range(64)]
        for row in (left, right):
            if [int(v, 16) for v in row[10:]] != predicted:
                raise ValueError(f'triangle mismatch at {row[:10]}')
        result.append(dict(inputs=left[1:9], mask=f'{mask:016x}', word=f'{color:08x}'))
    return result


def scanouts(path, frame, png):
    rows = []
    for scale in (1024, 512):
        for mode in (3, 515):
            native = rgb(reference(frame, W, H) if mode == 3 else frame)
            for field in (0, 1):
                pair = [rgb(Path(f'{path}.{mode}.{scale}.{field}.{k}').read_bytes()) for k in ENGINES]
                if pair[0] != pair[1] or len(pair[0]) != 640 * 240 * 3:
                    raise ValueError('scanout size or RGB mismatch')
                # NTSC starts at half-line 34. Guest VStart=37. HStart=108.
                image = b''.join(pair[0][6*i:6*i+3] for i in range(W, W*(H+1)))
                bad = [j for j in range(0, len(image), 3) if image[j:j+3] != native[j:j+3]]
                row = dict(frame=path.name, mode=mode, scale=scale, field=field,
                           rgb_sha256=hashlib.sha256(pair[0]).hexdigest(), vs_unit=len(bad))
                if scale == 1024:
                    row['columns'] = Counter((j//3) % W for j in bad)
                    if any(4 <= col < 317 for col in row['columns']):
                        raise ValueError('interior mismatch at unit scale')
                if path.name == 'original' and scale == 1024 and mode == 3:
                    errors = [j for j in range(0, len(image), 3) if image[j:j+3] != png[j:j+3]]
                    if len(errors) != 469 or errors[0] != 3*(128*W+40) or bad:
                        raise ValueError('CoverageTest reference changed')
                    row.update(png_errors=len(errors), first=[40, 128])
                rows.append(row)
    return rows


def run(adapter, folder):
    for name in ('FB.rgba', 'CoverageTest.png'):
        if sha256_or_none(folder / name) != FILES[name]:
            raise ValueError('pinned CoverageTest input required')
    w, h, png = decode_png_rgb(folder / 'CoverageTest.png')
    if (w, h) != (W, H):
        raise ValueError('wrong PNG dimensions')
    with tempfile.TemporaryDirectory() as tmp:
        frames = {Path(tmp)/'original': (folder/'FB.rgba').read_bytes(),
                  Path(tmp)/'full': pattern(False), Path(tmp)/'partial': pattern(True)}
        for path, data in frames.items():
            path.write_bytes(data)
        log = subprocess.check_output([adapter.resolve(), *frames], text=True, timeout=300)
        return dict(adapter=sha256_or_none(adapter), triangles=triangles(log),
                    fields=[row for p, f in frames.items() for row in scanouts(p, f, png)])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('adapter', type=Path)
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.adapter, args.folder), indent=2))
