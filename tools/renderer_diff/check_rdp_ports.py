"""Run synthetic RDP port, latched attribute and combiner controls."""
import argparse
from hashlib import sha256
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory


COMMAND = 0x1800
DEPTH = 0x3000
# RGBA5551. Tile 0 alternates solid and transparent texels. Tile 1 is green.
TEXELS = (0xF801, 0x07C0, 0x003F, 0xFFFE)
TMEM = struct.pack('>4H', *TEXELS) * 4 + bytes.fromhex('07c1') * 16 + bytes(4032)
CASES = ('boundary', 'shade', 'texture', 'depth', 'rgb', 'alpha', 'other-tile', 'lookahead')


def vector(case):
    # Ten state words and four edge words precede shade, texture and Z.
    attrs = COMMAND + 14 * 8
    fb = {'shade': attrs, 'texture': attrs + 64, 'depth': attrs + 112}.get(case, 0)
    depth = 0x03FFFFF8 if case == 'boundary' else DEPTH
    two = case in ('rgb', 'alpha', 'other-tile')
    flags = {'boundary': 16, 'depth': 32, 'alpha': 0x1008}.get(case, 0)
    # D-only selectors. Cycle two TEXEL1 uses cycle one's TEXEL0.
    rgb = {'texture': 1, 'rgb': 2, 'lookahead': 2, 'other-tile': 1, 'shade': 4}.get(case, 3)
    alpha = 2 if case == 'alpha' else 6
    words = [
        0x3F10000700000000 | fb, 0x3E00000000000000 | depth,
        0x3C00000000000000 | (rgb << 6) | alpha, 0x3A000000706050FF,
        0x2D00000000020008, 0x3510020000000000, 0x320000000001C004,
        0x3510020401000000, 0x320000000101C004, 0x2F000CF000000000 | (two << 52) | flags,
        # A two-row, eight-pixel span with S advancing one texel per pixel.
        0x0F80000800080000, 8 << 48, 0, 8 << 48,
    ]
    words += [0x00FF0080002000FF] + [0] * 7
    words += [0, 32 << 48] + [0] * 6
    words += [0x1800000000000000, 0, 0x2900000000000000]
    return struct.pack(f'>{len(words)}Q', *words), fb


def expected(case, stream, fb):
    ram = bytearray(4 << 20)
    hidden = bytearray(2 << 20)
    ram[0x318:0x31C] = struct.pack('>I', len(ram))
    ram[COMMAND:COMMAND + len(stream)] = stream
    for i in range(16):
        if case == 'boundary' or (case == 'alpha' and not TEXELS[i % 4] & 1):
            continue
        if case in ('rgb', 'texture', 'lookahead'):
            col = min((i % 8) + (case == 'lookahead'), 7)
            pixel = TEXELS[col % 4] | 1
        else:
            pixel = {'shade': 0xFC09, 'other-tile': 0x07C1}.get(case, 0x7315)
        struct.pack_into('>H', ram, fb + i * 2, pixel)
        hidden[fb // 2 + i] = 3
        if case == 'depth':
            struct.pack_into('>H', ram, DEPTH + i * 2, 0x0C00)
    return ram, hidden


def submit(runner, stream, bus, marker):
    with TemporaryDirectory() as folder:
        cmd, tex, out = (Path(folder) / name for name in ('stream', 'tex', 'out'))
        cmd.write_bytes(stream)
        tex.write_bytes(TMEM)
        proc = subprocess.run([runner, cmd, tex, bus, marker, out], capture_output=True,
                              timeout=15, check=True)
        if proc.stdout.splitlines() != [b'PROBE_OK']:
            raise ValueError('incomplete DP submission')
        return out.read_bytes(), out.with_suffix('.hidden').read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runner', type=Path)
    runner = parser.parse_args().runner.resolve()
    print('runner', sha256(runner.read_bytes()).hexdigest())
    print('tmem', sha256(TMEM).hexdigest())
    failures = []
    for case in CASES:
        stream, fb = vector(case)
        target = expected(case, stream, fb)
        first = submit(runner, stream, 'xbus', 'low')
        second = (submit(runner, stream, 'xbus', 'high') if case == 'boundary'
                  else submit(runner, stream, 'rdram', 'low'))
        ok = first == second == target
        print(case, sha256(stream).hexdigest(), 'exact' if ok else 'different')
        if not ok:
            failures.append(case)
    if failures:
        raise SystemExit('Failed controls: ' + ', '.join(failures))


if __name__ == '__main__':
    main()
