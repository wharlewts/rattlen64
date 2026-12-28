"""Controlled write width, delay slot and adjacent Count/Compare transfers."""
import argparse
import hashlib
import json
import struct
import subprocess
import tempfile
from dataclasses import dataclass, asdict
from pathlib import Path

import restore
from restore_replay import pinned, inspect, MODELS
from timer_prefix import replay


@dataclass(frozen=True)
class Transfer:
    gap: int
    sample: int
    distance: int = 4
    double: int = 0
    bd: int = 0
    ack: int = -1
    early: int = 0


OFF = restore.OFFSET - 16
HARDWARE = {f'{kind}{g}': Transfer(g, g-2, bd=int(kind == 'bd'))
            for kind in ('mt', 'bd') for g in (8, 9, 10)}
HARDWARE.update(adjacent=Transfer(1, 2, 0, early=1),
                ackminus1=Transfer(4, 5, 1, ack=3, early=1),
                ackminus2=Transfer(4, 5, 2, ack=3, early=1),
                ackafter=Transfer(9, 11, ack=10, early=1))
SOFTWARE = {f'dmt{g}': Transfer(g, g-2, double=1) for g in (8, 9, 10)}
LAYOUTS = {**HARDWARE, **SOFTWARE}


def expected(layout):
    if layout not in LAYOUTS.values():
        raise ValueError('unknown layout')
    words = [0x3c0a1234, 0x354a5678, 0x000a503c, 0x354a2000,
             0x24080000 | (-layout.distance & 0xffff), 0, 0, 0]
    body = [0x40884800] + [0]*13 + [0x40186800]
    body[layout.gap] = 0x40aa4800 if layout.double else 0x408a4800
    body[layout.sample] = 0x400f6800 if layout.early else 0x400f4800
    if layout.bd:
        body[layout.gap-1] = 0x10000002
        body[layout.gap+1] = 0x340f0055
    if layout.ack >= 0:
        body[layout.ack] = 0x40805800
    return struct.pack('>23I', *(words+body))


def assemble(layout):
    defines = [opt for k, v in asdict(layout).items()
               for opt in ('--defsym', f'{k.upper()}={v}')]
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['mips-linux-gnu-as', '-EB', '-mabi=32', '-march=vr4300',
                        *defines, '-o', 'transfer.o', restore.HERE/'restore_transfer.S'],
                       cwd=tmp, check=True)
        subprocess.run(['mips-linux-gnu-objcopy', '-O', 'binary', '-j', '.text',
                        'transfer.o', 'transfer.bin'], cwd=tmp, check=True)
        if (Path(tmp)/'transfer.bin').read_bytes() != expected(layout) + bytes(4):
            raise ValueError('unexpected transfer words or padding')
    return expected(layout)


def build(base, layout, code):
    if base[OFF:restore.OFFSET] != bytes(16) or code != expected(layout):
        raise ValueError('unexpected setup or measurement')
    out = bytearray(base)
    out[OFF:OFF+len(code)] = code
    struct.pack_into('>II', out, 16, *restore.mkz64.compute_cic6102_crc(out))
    return bytes(out)


FROZEN = '9fc7d4053a67c8c91a8360fba465d70e75042de2c859ec0af448c13a0a8abf6d'
SILENT = '1d23913bae7d85cc85f0020d3459ab494cfad3a7c0785072fb0fe215b51dcad3'


def inventory():
    rows = pinned(restore.TABLES/'restore-transfer.csv', FROZEN)
    mirrors = pinned(restore.TABLES/'restore-transfer-silent.csv', SILENT)
    result = {(row['layout'], row['model']): row for row in rows}
    silent = {row['layout']: row['silent_sha256'] for row in mirrors}
    if result.keys() != {(n, m) for n in LAYOUTS for m in MODELS} or silent.keys() != LAYOUTS.keys():
        raise ValueError('incomplete transfer inventory')
    if len(rows) != len(result) or len(mirrors) != len(silent):
        raise ValueError('duplicate transfer rows')
    for (name, _), row in result.items():
        if row['rom_sha256'] != result[name, 'original']['rom_sha256']:
            raise ValueError('inconsistent image hashes')
        row['silent_sha256'] = silent[name]
    return result


def write_pair(root, name, bases, row):
    code = assemble(LAYOUTS[name])
    (root/name).mkdir()
    for profile, key in zip(restore.PROFILES, ('rom_sha256', 'silent_sha256')):
        data = build(bases[profile], LAYOUTS[name], code)
        if hashlib.sha256(data).hexdigest() != row[key]:
            raise ValueError('rebuilt image mismatch')
        (root/name/(profile+'.z64')).write_bytes(data)


def pair(root, name, row, runner):
    rows = [replay(runner, root/name/(p+'.z64'), row[key], True, silent, warm=True)
            for p, key, silent in zip(restore.PROFILES, ('rom_sha256', 'silent_sha256'),
                                      (False, True))]
    result = inspect(name, *rows)
    values = result['next_order']
    fields = (*values[2015], *values['epc'], values['compare'])
    if fields != tuple(int(row[key], 16) for key in ('aux', 'cause', 'epc1', 'epc2', 'compare')):
        raise ValueError(f'{name} prediction changed')
    if result['digest'] != row['records_sha256']:
        raise ValueError(f'{name} record digest changed')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    build_cmd = sub.add_parser('build', help='write only defined MTC0 pairs')
    build_cmd.add_argument('k4', type=Path)
    build_cmd.add_argument('output', type=Path)
    run_cmd = sub.add_parser('replay', help='simulate all pairs in a temporary directory')
    run_cmd.add_argument('k4', type=Path)
    run_cmd.add_argument('runner', type=Path)
    run_cmd.add_argument('model', choices=MODELS+('gated',))
    args = parser.parse_args()
    bases = restore.controls(args.k4)
    meta = inventory()
    if args.command == 'build':
        args.output.mkdir()
        for name in HARDWARE:
            write_pair(args.output, name, bases, meta[name, 'original'])
        return
    runner = args.runner.resolve()
    digest = hashlib.sha256(runner.read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory() as tmp:
        for name in LAYOUTS:
            model = args.model
            if model == 'gated':
                model = 'original' if name in SOFTWARE else 'sample'
            row = meta[name, model]
            write_pair(Path(tmp), name, bases, row)
            result = pair(Path(tmp), name, row, runner)
            print(json.dumps(dict(result, runner_sha256=digest, model=args.model)), flush=True)


if __name__ == '__main__':
    main()
