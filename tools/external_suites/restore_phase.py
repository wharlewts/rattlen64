"""Rebuild and replay the 0xe94 and 0xe98 Count visibility probes."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import tempfile

import restore
from restore_fill import OFF
from restore_replay import pinned
from timer_prefix import KEYS, replay


@dataclass(frozen=True)
class Phase:
    sample_pc: int
    paired: bool
    second: int


LAYOUTS = {f"ph{pc & 255:x}{'dp' if paired else ''}-{arm}": Phase(pc, paired, second)
           for pc in (0x80000e98, 0x80000e94) for paired in (False, True)
           for arm, second in [('first', 0x3020), ('both', 0xea0)]}
BLOCK = struct.Struct('>23I')


def expected(layout):
    if layout not in LAYOUTS.values():
        raise ValueError('unknown phase layout')
    sample = [0x400f4800, 0] if layout.sample_pc == 0x80000e94 else [0, 0x400f4800]
    base, start = (0x3c19a410, 0x8f380010) if layout.paired else (0, 0)
    first, last = (start, 0x34090001) if layout.paired else (0x34090001, 0)
    tail = [0, 0x8f2e0010, 0, 0x01d8c023] if layout.paired else [0, 0, 0, 0x40186800]
    return BLOCK.pack(0x3c0b8000, 0xbd740e80, 0xbd740000 | layout.second, base,
                      0x2408fffc, first, 0x400a4800, last,
                      0x40884800, 0x400b4800, 0x400c4800, 0x400d4800,
                      0x400e4800, 0x2529ffff, 0x1520fff8, 0,
                      *sample, 0x408a4800, *tail)


def assemble(layout):
    words = expected(layout)
    flags = dict(SECOND=layout.second, PAIRED=int(layout.paired),
                 EARLY=int(layout.sample_pc == 0x80000e94))
    defines = [v for key, n in flags.items() for v in ('--defsym', f'{key}={n}')]
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['mips-linux-gnu-as', '-EB', '-mabi=32', '-march=vr4300',
                        *defines, '-o', 'phase.o', restore.HERE/'restore_phase.S'],
                       cwd=tmp, check=True)
        subprocess.run(['mips-linux-gnu-objcopy', '-O', 'binary', '-j', '.text',
                        'phase.o', 'phase.bin'], cwd=tmp, check=True)
        if (Path(tmp)/'phase.bin').read_bytes() != words + bytes(4):
            raise ValueError('unexpected phase words or padding')
    return words


def build(base, layout, words):
    if base[OFF:restore.OFFSET] != bytes(16) or words != expected(layout):
        raise ValueError('unexpected original slots or replacement')
    out = bytearray(base)
    out[OFF:OFF+len(words)] = words
    struct.pack_into('>II', out, 16, *restore.mkz64.compute_cic6102_crc(out))
    return bytes(out)


FROZEN = 'cf91450d81b4a1790b24deefe70ac14dd9ff11ce85c2126c1dc0acd3954f67ef'


def inventory():
    rows = pinned(restore.TABLES/'restore-phase.csv', FROZEN)
    result = {row['layout']: row for row in rows}
    images = {r[k] for r in rows for k in ('rom_sha256', 'silent_sha256')}
    if len(result) != len(rows) or result.keys() != LAYOUTS.keys() or len(images) != 2*len(rows):
        raise ValueError('invalid phase inventory')
    for name, layout in LAYOUTS.items():
        row = result[name]
        if (row['words_sha256'] != sha256(expected(layout)).hexdigest()
                or int(row['sample_pc'], 16) != layout.sample_pc
                or int(row['second_fill'], 16) != 0x80000000 + layout.second
                or row['detail'] != ('DPC' if layout.paired else 'Cause')):
            raise ValueError('phase identity mismatch')
    return result


def images(k4, output):
    bases = restore.controls(k4)
    output.mkdir()
    for name, row in inventory().items():
        layout = LAYOUTS[name]
        code = assemble(layout)
        (output/name).mkdir()
        for profile, key in zip(restore.PROFILES, ('rom_sha256', 'silent_sha256')):
            data = build(bases[profile], layout, code)
            if sha256(data).hexdigest() != row[key]:
                raise ValueError('phase ROM hash mismatch')
            (output/name/(profile+'.z64')).write_bytes(data)


def inspect(layout, normal, silent):
    if len(normal) != len(KEYS) or len(silent) != len(KEYS):
        raise ValueError('incomplete phase observer pair')
    diff = []
    for key, a, b in zip(KEYS, normal, silent):
        if a != b:
            if not layout.paired or key not in ((2011, 0), (2015, 0)) or a[0] != b[0]:
                raise ValueError(f'unexpected phase observer drift at {key}')
            diff.append(key)
    return diff


def pair(runner, root, name, row, pipeline):
    rows = [replay(runner, root/name/(p+'.z64'), row[key], pipeline, silent, warm=True)
            for p, key, silent in zip(restore.PROFILES, ('rom_sha256', 'silent_sha256'),
                                      (False, True))]
    diff = inspect(LAYOUTS[name], *rows)
    visits = [[r[KEYS.index(key)] for key in ((2011, 0), (2015, 0))] for r in rows]
    return dict(layout=name, pipeline=pipeline, profiles=visits, observer_differences=diff)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    builder = sub.add_parser('build')
    builder.add_argument('k4', type=Path)
    builder.add_argument('output', type=Path)
    runner = sub.add_parser('replay')
    runner.add_argument('runner', type=Path)
    runner.add_argument('images', type=Path)
    runner.add_argument('--pipeline', action='store_true')
    args = parser.parse_args()
    if args.command == 'build':
        images(args.k4, args.output)
        return
    exe = args.runner.resolve()
    digest = sha256(exe.read_bytes()).hexdigest()
    for name, row in inventory().items():
        out = pair(exe, args.images, name, row, args.pipeline)
        print(json.dumps(dict(out, runner_sha256=digest)), flush=True)


if __name__ == '__main__':
    main()
