"""Build and replay interleaved endpoint padding controls."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import tempfile

import critical_word as cw
import restore
from restore_replay import pinned
from timer_prefix import KEYS, replay


@dataclass(frozen=True)
class Layout:
    state: str
    order: str
    request_pa = 0x200c40
    other_pa = 0x200c48

    @property
    def pads(self):
        return tuple(map(int, self.order))

    @property
    def conflict(self):
        return self.state == 'x13'

    @property
    def prime_pa(self):
        return self.request_pa ^ (8192 if self.conflict else 0)

    def parameters(self):
        if self not in LAYOUTS.values():
            raise ValueError('unknown interleave layout')
        return dict(PRIME=self.prime_pa & 65535, PRIME_VALUE=0x369a if self.conflict else 0x1357,
                    PAD0=self.pads[0], PAD1=self.pads[1])


LAYOUTS = {f'ci-{state}-{order}': Layout(state, order)
           for order in ('00', '01', '10') for state in ('hot', 'x13')}


def arm(prime, pad, second):
    ends = [0x400b4800, 0x400c4800, 0x400a4800]
    ends.insert(0 if pad else 3, 0)
    return [
        0x8cad0000 | prime, 0, 0x01a36826, 0x004d1025, 0, 0x2508ffff, 0,
        0x40094800, 0x400d4800, 0x400e4800, 0,
        0x8caa0c40, 0x01465026, 0x004a1025, 0x01c97023, *ends,
        0x39ce0001, 0x032ec825, 0x01a97023, 0x000e7042, 0x032ec825,
        0x014b7023, 0x39ce0001, 0x032ec825, 0x018b7023, 0x000e7042, 0x032ec825,
        0x012d4821, 0x016c5821, 0x01697023, 0x030ec021 if second else 0x01ee7821,
        0x8cac0c48, 0, 0x01876026, 0x004c1025, 0x1500ffb1 if second else 0x15000001, 0,
    ]


def expected(layout):
    """Independent 120-word encoding, including delay slots and alignment fill."""
    if layout not in LAYOUTS.values():
        raise ValueError('unknown interleave layout')
    prime, value = {'x13': (0x2c40, 0x369a), 'hot': (0x0c40, 0x1357)}[layout.state]
    return cw.BLOCK.pack(
        0x3c058020, 0x3c08a020, 0xbcb10c40, 0xbcb12c40,
        0x34091357, 0x340a2468, 0x340b369a, 0x340c48cd,
        0xad090c40, 0xad0a0c48, 0xad0b2c40, 0xad0c2c48, 0x0000000f,
        0x34061357, 0x34072468, 0x34030000 | value,
        0x34080040, 0x34010001, 0, 0,
        0x340f0000, 0x34180000, 0x34190000, 0x34020000, 0,
        *arm(prime, layout.order == '10', False), *arm(prime, layout.order == '01', True),
        0x10200004, 0, 0x34081000, 0x1000ffa7, 0x34010000,
        0xac8f0000, 0xac980004, 0xac990008, 0xac82000c, 0x03e00008, 0, 0, 0, 0, 0)


def guard(layout, words):
    if words != expected(layout):
        raise ValueError('unexpected interleave program')
    ops = cw.BLOCK.unpack(words)
    branches = {i: i+1+((w & 65535) ^ 32768)-32768 for i, w in enumerate(ops) if w >> 26 in (4, 5)}
    if branches != {63: 65, 103: 25, 105: 110, 108: 20}:
        raise ValueError('unexpected branch target')
    accesses = []
    bases = {5: (ops[0] & 65535) << 16, 8: (ops[1] & 65535) << 16}
    for i, w in enumerate(ops):
        op, rs = w >> 26, (w >> 21) & 31
        if op < 32 or (rs == 4 and 110 <= i <= 113 and op == 43):
            continue
        if rs not in bases or (rs == 8 and i > 11):
            raise ValueError('unexpected memory base')
        address = bases[rs] + ((w & 65535) ^ 32768) - 32768
        accesses.append((i, op, address - (0xa0000000 if op == 43 else 0x80000000)))
    wanted = [(2, 47, 0x200c40), (3, 47, 0x202c40)]
    wanted += [(i, 43, pa) for i, pa in enumerate(sorted(cw.SCRATCH), 8)]
    for i in (25, 65):
        wanted += [(i, 35, layout.prime_pa), (i+11, 35, layout.request_pa), (i+34, 35, layout.other_pa)]
    if accesses != wanted:
        raise ValueError('unexpected scratch addresses')


def assemble(layout):
    params = [arg for k, v in layout.parameters().items() for arg in ('--defsym', f'{k}={v}')]
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['mips-linux-gnu-as', '-EB', '-mabi=32', '-march=vr4300',
                        *params, '-o', 'ci.o', restore.HERE/'critical_interleave.S'],
                       cwd=tmp, check=True)
        subprocess.run(['mips-linux-gnu-objcopy', '-O', 'binary', '-j', '.text',
                        'ci.o', 'ci.bin'], cwd=tmp, check=True)
        words = (Path(tmp)/'ci.bin').read_bytes()
    guard(layout, words)
    return words


def build(base, layout, words):
    guard(layout, words)
    if sha256(base[cw.OFFSET:cw.OFFSET+cw.BLOCK.size]).hexdigest() != cw.BASE_BLOCK:
        raise ValueError('wrong linked kernel')
    out = bytearray(base)
    out[cw.OFFSET:cw.OFFSET+cw.BLOCK.size] = words
    struct.pack_into('>II', out, 16, *restore.mkz64.compute_cic6102_crc(out))
    return bytes(out)


INVENTORY_SHA = '7f43d5cbece00592717a6fd8d168e93b816a01a2ad5b8530d280f283559613a6'


def inventory():
    data = pinned(restore.TABLES/'critical-interleave.csv', INVENTORY_SHA)
    result = {row['layout']: row for row in data}
    hashes = {row[k] for row in data for k in ('rom_sha256', 'silent_sha256')}
    if list(result) != list(LAYOUTS) or len(result) != len(data) or len(hashes) != 2*len(data):
        raise ValueError('invalid interleave inventory')
    for name, layout in LAYOUTS.items():
        row = result[name]
        for key in ('prime_pa', 'request_pa', 'other_pa'):
            if int(row[key], 16) != getattr(layout, key):
                raise ValueError('physical address changed')
        if (row['state'], row['order'], row['pad0'] + row['pad1']) != (
                layout.state, layout.order, layout.order):
            raise ValueError('layout identity changed')
        if row['words_sha256'] != sha256(expected(layout)).hexdigest():
            raise ValueError('instruction hash changed')
    return result


def inspect(layout, records, pipeline):
    """Samples contain arm zero, arm one, shared marker mask, shared load error."""
    if len(records) != 2 or any(len(r) != len(KEYS) for r in records):
        raise ValueError('incomplete observer pair')
    differences, samples = [], []
    for key, a, b in zip(KEYS, *records):
        if a != b:
            if not layout.conflict or key not in ((2011, 0), (2015, 0)):
                raise ValueError(f'unexpected observer difference at {key}')
            differences.append(key)
    for seq in records:
        values = dict(zip(KEYS, seq))
        for case in (2011, 2015):
            sums, masks = values[case, 0], values[case, 1]
            if not all(sums) or tuple(masks) != (0 if pipeline else 3, 0):
                raise ValueError(f'unexpected arm totals or masks at {case}')
            samples.append([*sums, *masks])
    return dict(samples=samples, observer_differences=differences)


def images(k4, output, layouts=LAYOUTS, table=inventory):
    bases = restore.controls(k4)
    output.mkdir()
    for name, row in table().items():
        layout = layouts[name]
        words = assemble(layout)
        (output/name).mkdir()
        for profile, key in zip(restore.PROFILES, ('rom_sha256', 'silent_sha256')):
            rom = build(bases[profile], layout, words)
            if sha256(rom).hexdigest() != row[key]:
                raise ValueError('interleave ROM hash mismatch')
            (output/name/(profile+'.z64')).write_bytes(rom)


def diagnostic(layout, records, pipeline):
    """Retain every unexpected observer delta. Both measured pairs still have to pass."""
    samples = []
    for sequence in records:
        samples.extend(inspect(layout, [sequence, sequence], pipeline)['samples'][:2])
    measured, unexpected = [], []
    for key, first, second in zip(KEYS, *records):
        if first == second:
            continue
        if layout.conflict and key in ((2011, 0), (2015, 0)):
            measured.append(key)
        else:
            unexpected.append([key, first, second])
    return dict(samples=samples, observer_differences=measured, unresolved=unexpected)


def main(layouts=LAYOUTS, table=inventory, description=__doc__):
    parser = argparse.ArgumentParser(description=description)
    sub = parser.add_subparsers(dest='command', required=True)
    builder = sub.add_parser('build')
    builder.add_argument('k4', type=Path)
    builder.add_argument('output', type=Path)
    checker = sub.add_parser('replay')
    checker.add_argument('runner', type=Path)
    checker.add_argument('images', type=Path)
    checker.add_argument('--pipeline', action='store_true')
    checker.add_argument('--diagnostic', action='store_true',
                         help='retain out-of-window disagreements as unresolved')
    args = parser.parse_args()
    if args.command == 'build':
        images(args.k4, args.output, layouts, table)
        return
    runner = args.runner.resolve()
    digest = sha256(runner.read_bytes()).hexdigest()
    for name, row in table().items():
        records = [replay(runner, args.images/name/(profile+'.z64'), row[key],
                          args.pipeline, i == 1, warm=True)
                   for i, (profile, key) in enumerate(zip(restore.PROFILES, ('rom_sha256', 'silent_sha256')))]
        result = (diagnostic if args.diagnostic else inspect)(layouts[name], records, args.pipeline)
        print(json.dumps(dict(result, layout=name, pipeline=args.pipeline, runner_sha256=digest)),
              flush=True)


if __name__ == '__main__':
    main()
