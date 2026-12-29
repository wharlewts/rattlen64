"""Build and replay clean LW intervals with same- and split-bank priming."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import tempfile

import critical_pair as cq
from critical_pair import inspect
import critical_word as cw
import restore
from restore_replay import pinned
from timer_prefix import replay


@dataclass(frozen=True)
class Phase(cq.Phase):
    split: bool = False
    remote: bool = False

    @property
    def state(self):
        if self.remote:
            return 'remote'
        if self.split:
            return 'split'
        return 'same' if self.conflict else 'hot'

    @property
    def request_bank(self):
        return {'a': 2, 'b': 3, 'x': 6, 'y': 7}[self.kind]

    @property
    def prime_bank(self):
        return self.request_bank ^ (4 if self.remote else int(self.split))

    def base(self):
        if self not in LAYOUTS.values() and self not in EXPANSION.values():
            raise ValueError('unknown bank layout')
        # Both request banks target the lower scratch line at offset 0xc40.
        return cw.Layout(cw.A, self.offset, self.conflict, 0)

    def parameters(self):
        return dict(super().parameters(),
                    REQUEST_K0=0x8000 | (self.request_bank << 4),
                    REQUEST_K1=0xa000 | (self.request_bank << 4),
                    PRIME_K0=0x8000 | (self.prime_bank << 4),
                    PRIME_K1=0xa000 | (self.prime_bank << 4))


LAYOUTS = {f'cb-{kind}{offset}-{state}': Phase(kind, offset, state != 'hot', state == 'split')
           for kind in 'ab' for state in ('hot', 'same', 'split') for offset in (0, 8)}


EXPANSION = {f'ce-{kind}0-{state}': Phase(kind, 0, state != 'hot', state == 'split', state == 'remote')
             for kind in 'xy' for state in ('hot', 'same', 'split', 'remote')}


def reference(layout):
    if layout not in LAYOUTS.values() and layout not in EXPANSION.values():
        raise ValueError('unknown bank layout')
    return cq.Phase('a', layout.offset, layout.conflict)


def expected(layout):
    """Independently encode the two base selections and retain the entire timed tail."""
    words = list(cw.BLOCK.unpack(cq.expected(reference(layout))))
    request = {'a': 0x20, 'b': 0x30, 'x': 0x60, 'y': 0x70}[layout.kind]
    prime = request
    if layout.split:
        prime = {'a': 0x30, 'b': 0x20, 'x': 0x70, 'y': 0x60}[layout.kind]
    if layout.remote:
        prime = {'x': 0x20, 'y': 0x30}[layout.kind]
    words[:20] = [
        0x3c058000 | request, 0x3c08a000 | request, 0x3c0f8000 | prime,
        0xbcb10c40, 0xbdf12c40, 0x3c0fa000 | prime,
        *words[4:10], 0xadeb2c40, 0xadec2c48, *words[12:18],
    ]
    first = 0x2c40 if layout.conflict else 0x0c40
    words[32:37] = [0x3c0d8000 | prime, 0x8dad0000 | first, 0, 0x01a36826, 0x004d1025]
    return cw.BLOCK.pack(*words)


def guard(layout, words):
    if words != expected(layout):
        raise ValueError('unexpected bank program')
    original = cq.expected(reference(layout))
    cq.guard(reference(layout), original)
    old, new = cw.BLOCK.unpack(original), cw.BLOCK.unpack(words)
    if old[24:32] != new[24:32] or old[37:] != new[37:]:
        raise ValueError('accumulator reset or timed instructions changed')
    # Decode the effective physical addresses from the emitted LUI and memory words.
    def physical(base, access):
        return ((new[base] & 0x1fff) << 16) + (new[access] & 0xffff)

    target = (layout.request_bank << 20) + cw.A
    second = (layout.prime_bank << 20) + cw.B
    loads = [physical(32, 33), physical(0, 44), physical(0, 68)]
    valid = [second if layout.conflict else target, target + layout.offset,
             target + (layout.offset ^ 8)]
    if loads != valid or [physical(0, 3), physical(2, 4)] != [target, second]:
        raise ValueError('unexpected prime, target or invalidation address')
    stores = [physical(1, 10), physical(1, 11), physical(5, 12), physical(5, 13)]
    if stores != [target, target+8, second, second+8]:
        raise ValueError('unexpected uncached setup addresses')


def assemble(layout):
    params = [arg for k, v in layout.parameters().items() for arg in ('--defsym', f'{k}={v}')]
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['mips-linux-gnu-as', '-EB', '-mabi=32', '-march=vr4300',
                        *params, '-o', 'cb.o', restore.HERE/'critical_bank.S'],
                       cwd=tmp, check=True)
        subprocess.run(['mips-linux-gnu-objcopy', '-O', 'binary', '-j', '.text',
                        'cb.o', 'cb.bin'], cwd=tmp, check=True)
        words = (Path(tmp)/'cb.bin').read_bytes()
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


PLAN_SHA = '9719d239765d1b00f6762e1fc69827396a4df7b7215f3850c7f79351ce0c227f'


def plan():
    raw = (restore.TABLES/'critical-bank-plan.json').read_bytes()
    if sha256(raw).hexdigest() != PLAN_SHA:
        raise ValueError('critical bank plan changed')
    return json.loads(raw)


def inventory():
    data = pinned(restore.TABLES/'critical-bank.csv', plan()['inventory_sha256'])
    return validate(data, LAYOUTS)


def validate(data, layouts):
    result = {row['layout']: row for row in data}
    hashes = {row[k] for row in data for k in ('rom_sha256', 'silent_sha256')}
    if list(result) != list(layouts) or len(result) != len(data) or len(hashes) != 2*len(data):
        raise ValueError('invalid critical bank inventory')
    for name, layout in layouts.items():
        p = layout.parameters()
        row = result[name]
        for key in ('prime', 'request', 'other'):
            bank = layout.prime_bank if key == 'prime' else layout.request_bank
            if int(row[key+'_pa'], 16) != (bank << 20) + p[key.upper()]:
                raise ValueError('physical address changed')
        if row['words_sha256'] != sha256(expected(layout)).hexdigest():
            raise ValueError('instruction hash changed')
    return result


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
                raise ValueError('critical bank ROM hash mismatch')
            (output/name/(profile+'.z64')).write_bytes(rom)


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
        result = inspect(layouts[name], records, args.pipeline)
        print(json.dumps(dict(result, layout=name, pipeline=args.pipeline, runner_sha256=digest)),
              flush=True)


if __name__ == '__main__':
    main()
