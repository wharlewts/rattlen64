"""Check every integrated DP probe row against a fixed command and result table."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'tools/verify_cleanroom'))
from replay_core import tree_digest

GUARD, BASE, ALT = 0xA5A5A5A5, 0x11223344, 0x55667788
# Each pair gives the RDRAM list then the SP DMEM list.
PAIRS = [
    [('base', 'base')] * 2,      # no submission
    [('base', 'base')] * 2,
    [('decoy', 'base')] * 2,
    [('base', 'decoy')] * 2,
    [('pipe', 'base'), ('base', 'pipe')],
    [('short', 'base'), ('base', 'short')],
    [('color', 'base'), ('base', 'color')],
    [('base', 'base')] * 2,      # empty submission
]
# Color, last X coordinate, and final opcode.
LISTS = {'base': (BASE, 2, 0x29), 'decoy': (ALT, 1, 0x27), 'pipe': (BASE, 2, 0x27),
         'short': (BASE, 1, 0x29), 'color': (ALT, 2, 0x29)}


def commands(name):
    color, x, last = LISTS[name]
    return [0x3F << 56 | 3 << 51 | 3 << 32 | 0x100000, 0x2F << 56 | 3 << 52,
            0x37 << 56 | color, 0x36 << 56 | x << 46 | 1 << 14, last << 56]


def observation(variant, source):
    color, x, last = LISTS[PAIRS[variant][source][source]]
    active = variant not in (0, 7)
    sync = int(active and last == 0x29)
    start = 0 if variant == 0 else 0x200
    end = 0x228 if active else start
    status = 0x80 if sync or variant == 0 else 0xA8
    pixels = [GUARD] * 4
    if active:
        pixels[1:x + 1] = [color] * x
    return [source, variant, 0x81 - source, start, end, end, status | source,
            5 if active else 0, sync, sync, sync << 5, color if active else 0, *pixels, 'true']


def check(data):
    actual = data.decode('ascii').splitlines()
    if len(actual) != 48:
        raise ValueError(f'expected 16 triples, got {len(actual)} lines')
    for variant, cases in enumerate(PAIRS):
        for source, (ram, sp) in enumerate(cases):
            expected = [commands(ram), commands(sp), observation(variant, source)]
            for index, values in enumerate(expected):
                line = actual[(variant * 2 + source) * 3 + index]
                if line != ' '.join(map(str, values)):
                    raise ValueError(f'variant={variant} source={source} row={index}: {line!r} expected {values}')
    return dict(rows=16, stdout_sha256=sha256(data).hexdigest(),
                lists={n: sha256(struct.pack('>5Q', *commands(n))).hexdigest() for n in LISTS})


def main():
    result = subprocess.run(['cargo-rattle', 'run', '-j', '8'], cwd=HERE, check=True,
                            stdout=subprocess.PIPE, timeout=180)
    report = check(result.stdout)
    report.update(tree=tree_digest(ROOT / 'crates'),
                  fixture_sha256=sha256((HERE / 'src/main.rt').read_bytes()).hexdigest())
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
