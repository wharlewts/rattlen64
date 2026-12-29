"""Build and replay same-set clean LW timing controls for the VR4300."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
import secrets
from pathlib import Path
import struct
import subprocess
import tempfile

import restore
from restore_replay import pinned
from restore_pairs import run
from timer_prefix import KEYS, parse


A, B = 0x0c40, 0x2c40
VALUES = {A: 0x1357, A+8: 0x2468, B: 0x369a, B+8: 0x48cd}
OFFSET = 0x1960 + 0xd40 - 0x400
BLOCK = struct.Struct('>120I')
ITERATIONS = 2048


@dataclass(frozen=True)
class Layout:
    target: int
    offset: int
    conflict: bool
    pad: int

    def parameters(self):
        if self not in LAYOUTS.values():
            raise ValueError('unknown critical word layout')
        prime = self.target ^ (0x2000 if self.conflict else 0)
        request = self.target + self.offset
        other = request ^ 8
        return dict(PRIME=prime, REQUEST=request, OTHER=other, PAD=self.pad,
                    PRIME_VALUE=VALUES[prime], REQUEST_VALUE=VALUES[request],
                    OTHER_VALUE=VALUES[other])


LAYOUTS = {f'cw-{kind}{offset}-{state}': Layout(tag, offset, state == 'miss', pad)
           for kind, tag, pad in [('a', A, 0), ('p', A, 2), ('b', B, 0)]
           for state in ('hot', 'miss') for offset in (0, 8)}


def expected(layout):
    """Encode the reviewed sequence independently, including all branch targets."""
    x = layout.parameters()
    words = [
        0x3c058020, 0x3c08a020, 0xbcb10c40, 0xbcb12c40,
        0x34091357, 0x340a2468, 0x340b369a, 0x340c48cd,
        0xad090c40, 0xad0a0c48, 0xad0b2c40, 0xad0c2c48, 0x0000000f,
        0x34060000 | x['REQUEST_VALUE'], 0x34070000 | x['OTHER_VALUE'],
        0x34030000 | x['PRIME_VALUE'], 0x34080020, 0x34010001, *([0]*6),
        0x340f0000, 0x34180000, 0x34190000, 0x34020000, 0, 0, 0, 0,
        0x8cad0000 | x['PRIME'], 0, 0x01a36826, 0x030dc025, 0, 0, 0, 0,
        0x40094800, 0, 0, 0, 0x8caa0000 | x['REQUEST'], 0x01465026, 0x032ac825, 0,
        *([0]*layout.pad), 0x400b4800, *([0]*(5-layout.pad)),
        0x8cac0000 | x['OTHER'], 0, 0x01876026, 0x004c1025,
        0x01697023, 0x01ee7821, 0x2508ffff, 0x1500ffe2, 0,
        0x10200004, 0, 0x34080800, 0x1000ffd5, 0x34010000,
        0xac8f0000, 0xac980004, 0xac990008, 0xac82000c, 0x03e00008, 0,
    ]
    return BLOCK.pack(*words, *([0]*46))


def assemble(layout):
    words = expected(layout)
    params = [arg for k, v in layout.parameters().items() for arg in ('--defsym', f'{k}={v}')]
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['mips-linux-gnu-as', '-EB', '-mabi=32', '-march=vr4300',
                        *params, '-o', 'cw.o', restore.HERE/'critical_word.S'],
                       cwd=tmp, check=True)
        subprocess.run(['mips-linux-gnu-objcopy', '-O', 'binary', '-j', '.text',
                        'cw.o', 'cw.bin'], cwd=tmp, check=True)
        if (Path(tmp)/'cw.bin').read_bytes() != words:
            raise ValueError('critical word assembly mismatch')
    return words


BASE_BLOCK = 'e9ed3aa05132f17d95fffb4d0e8a4254924930e1888de79e1cdf1ae5be9887ab'
SCRATCH = {0x00200c40, 0x00200c48, 0x00202c40, 0x00202c48}


def guard(layout, words):
    """Whitelist all memory operations. Only the original output stores use $a0."""
    ins = BLOCK.unpack(words)
    if ins[:2] != (0x3c058020, 0x3c08a020):
        raise ValueError('scratch segment base changed')
    loads, stores, invalidates = [], [], []
    for i, word in enumerate(ins):
        op, base = word >> 26, (word >> 21) & 31
        address = 0x00200000 + (word & 0xffff)
        if op == 0x23 and base == 5:
            loads.append(address)
        elif op == 0x2b and base == 8:
            stores.append(address)
        elif op == 0x2f and base == 5:
            invalidates.append(address)
        elif op >= 0x20 and not (op == 0x2b and base == 4 and 68 <= i < 72):
            raise ValueError('unexpected memory operation')
    if (stores != sorted(SCRATCH) or invalidates != sorted(SCRATCH)[::2]
            or len(loads) != 3 or not set(loads) <= SCRATCH):
        raise ValueError('scratch region mismatch')
    if words != expected(layout):
        raise ValueError('unexpected critical word program')


def build(base, layout, words):
    guard(layout, words)
    if sha256(base[OFFSET:OFFSET+BLOCK.size]).hexdigest() != BASE_BLOCK:
        raise ValueError('wrong linked kernel')
    out = bytearray(base)
    out[OFFSET:OFFSET+BLOCK.size] = words
    struct.pack_into('>II', out, 16, *restore.mkz64.compute_cic6102_crc(out))
    return bytes(out)


PLAN_SHA = '1ace66ee5318a0854516e5cbd1081386d8b2dd4ad44fe05fa3f46acfa2643b46'


def plan():
    raw = (restore.TABLES/'critical-word-plan.json').read_bytes()
    if sha256(raw).hexdigest() != PLAN_SHA:
        raise ValueError('critical word plan changed')
    return json.loads(raw)


def inventory():
    data = pinned(restore.TABLES/'critical-word.csv', plan()['inventory_sha256'])
    result = {r['layout']: r for r in data}
    images = {r[k] for r in data for k in ('rom_sha256', 'silent_sha256')}
    if list(result) != list(LAYOUTS) or len(result) != len(data) or len(images) != 2*len(data):
        raise ValueError('invalid critical word inventory')
    for name, layout in LAYOUTS.items():
        row = result[name]
        p = layout.parameters()
        for key in ('prime', 'request', 'other'):
            if int(row[key+'_pa'], 16) != 0x200000 + p[key.upper()]:
                raise ValueError('physical address changed')
        if row['words_sha256'] != sha256(expected(layout)).hexdigest():
            raise ValueError('instruction hash changed')
    return result


def images(k4, output):
    bases = restore.controls(k4)
    output.mkdir()
    for name, row in inventory().items():
        layout = LAYOUTS[name]
        words = assemble(layout)
        (output/name).mkdir()
        for profile, key in zip(restore.PROFILES, ('rom_sha256', 'silent_sha256')):
            rom = build(bases[profile], layout, words)
            if sha256(rom).hexdigest() != row[key]:
                raise ValueError('critical word ROM hash mismatch')
            (output/name/(profile+'.z64')).write_bytes(rom)


def inspect(layout, records):
    if len(records) != 2 or any(len(r) != len(KEYS) for r in records):
        raise ValueError('incomplete critical word pair')
    drift = []
    for key, normal, silent in zip(KEYS, *records):
        if normal != silent:
            if not layout.conflict or key not in ((2011, 0), (2015, 0)) or normal[1] != silent[1]:
                raise ValueError(f'unexpected observer change at {key}')
            drift.append(key)
    sums = []
    for sequence in records:
        pairs = dict(zip(KEYS, sequence))
        for case in (2011, 2015):
            total, prime = pairs[case, 0]
            if total == 0 or prime or any(pairs[case, 1]):
                raise ValueError(f'empty interval or data mismatch at {case}')
        sums.append([pairs[case, 0][0] for case in (2011, 2015)])
    return dict(sums=sums, observer_differences=drift)


def pair(runner, root, name, meta, pipeline, shared):
    records = []
    nonces = []
    for i, profile in enumerate(restore.PROFILES):
        image = (root/name/(profile+'.z64')).read_bytes()
        key = 'silent_sha256' if i else 'rom_sha256'
        if sha256(image).hexdigest() != meta[key]:
            raise ValueError('critical word ROM hash mismatch')
        nonce = bytes.fromhex(nonces[0]) if i and shared else secrets.token_bytes(8)
        nonces.append(nonce.hex())
        log = run(runner, image, nonce, pipeline)
        records.append(parse(log, nonce, pipeline, i == 1, warm=True))
    return dict(layout=name, pipeline=pipeline, nonces=nonces, **inspect(LAYOUTS[name], records))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    builder = sub.add_parser('build')
    builder.add_argument('k4', type=Path)
    builder.add_argument('output', type=Path)
    replay = sub.add_parser('replay')
    replay.add_argument('runner', type=Path)
    replay.add_argument('images', type=Path)
    replay.add_argument('--pipeline', action='store_true')
    replay.add_argument('--shared', action='store_true',
                        help='use one nonce per emulator pair for a transport control')
    args = parser.parse_args()
    if args.command == 'build':
        images(args.k4, args.output)
        return
    runner = args.runner.resolve()
    digest = sha256(runner.read_bytes()).hexdigest()
    for name, row in inventory().items():
        result = pair(runner, args.images, name, row, args.pipeline, args.shared)
        print(json.dumps(dict(result, runner_sha256=digest)), flush=True)


if __name__ == '__main__':
    main()
