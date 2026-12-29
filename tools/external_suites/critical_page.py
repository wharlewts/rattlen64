"""Build and replay paired Count probes with one-bit prime-address changes."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import tempfile

import critical_bank as cb
from critical_pair import inspect
import critical_word as cw
import restore
from restore_replay import pinned
from timer_prefix import KEYS, replay


@dataclass(frozen=True)
class Phase:
    kind: str
    offset: int
    bit: int | None
    pad: int = 0
    marked = extra = True

    @property
    def conflict(self):
        return self.bit is not None

    @property
    def state(self):
        if self.pad:
            return 'x13pad' if self.conflict else 'pad'
        return f'x{self.bit}' if self.conflict else 'hot'

    @property
    def group(self):
        return 'control' if self.pad else {'a': 'calibration', 'b': 'held'}[self.kind]

    @property
    def target(self):
        return {'a': 0x200c40, 'b': 0x600d40}[self.kind]

    @property
    def prime_pa(self):
        return self.target ^ (1 << self.bit) if self.conflict else self.target

    @property
    def request_pa(self):
        return self.target + self.offset

    @property
    def other_pa(self):
        return self.request_pa ^ 8

    def parameters(self):
        if self not in LAYOUTS.values():
            raise ValueError('unknown page layout')
        p = cb.Phase('a', self.offset, self.conflict).parameters()
        # Hot controls still initialize the separate bit-13 tag. Its upper
        # half matches the target's. LW and CACHE sign-extend the low half.
        second = self.prime_pa if self.conflict else self.target ^ 8192
        hi, lo = divmod(second + 32768, 65536)
        base = self.target >> 16
        return dict(p, LINE=self.target & 65535, SECOND=lo-32768, PAD=self.pad,
                    PRIME=lo-32768 if self.conflict else self.target & 65535,
                    REQUEST=self.request_pa & 65535, OTHER=self.other_pa & 65535,
                    REQUEST_K0=0x8000 | base, REQUEST_K1=0xa000 | base,
                    PRIME_K0=0x8000 | hi, PRIME_K1=0xa000 | hi)


LAYOUTS = {}
for kind in 'ab':
    for bit in (None, *range(13, 21), 22):
        if kind == 'a' and bit == 22:
            continue
        for offset in (0, 8):
            phase = Phase(kind, offset, bit)
            LAYOUTS[f'cg-{kind}{offset}-{phase.state}'] = phase
LAYOUTS['cg-a0-pad'] = Phase('a', 0, None, 1)
LAYOUTS['cg-a0-x13pad'] = Phase('a', 0, 13, 1)


def expected(layout):
    """Encode against the reviewed bank program independently of parameters()."""
    if layout not in LAYOUTS.values():
        raise ValueError('unknown page layout')
    words = list(cw.BLOCK.unpack(cb.expected(cb.Phase('a', layout.offset, layout.conflict))))
    target = 0x200c40 if layout.kind == 'a' else 0x600d40
    second = target + (1 << (layout.bit or 13))
    if layout.bit == 22:
        second = 0x200d40
    high = (second >> 16) + int(layout.bit == 15)
    words[0] = 0x3c058000 | (target >> 16)
    words[1] = 0x3c08a000 | (target >> 16)
    for i in (2, 5, 32):
        words[i] = (words[i] & 0xffff0000) | (0xa000 if i == 5 else 0x8000) | high
    for i, pa in [(3, target), (4, second), (10, target), (11, target+8),
                  (12, second), (13, second+8), (33, second if layout.conflict else target),
                  (44, target+layout.offset), (68, target+8-layout.offset)]:
        words[i] = (words[i] & 0xffff0000) | (pa & 65535)
    if layout.pad:
        words[48:52] = [0, *words[48:51]]
    return cw.BLOCK.pack(*words)


def decode(words):
    """Decode scratch addresses from the register fields and signed offsets."""
    bases, accesses = {}, []
    for i, word in enumerate(cw.BLOCK.unpack(words)):
        op, rs, rt = word >> 26, (word >> 21) & 31, (word >> 16) & 31
        if op == 15:
            bases[rt] = (word & 65535) << 16
        elif op >= 32:
            if op == 43 and rs == 4 and 81 <= i <= 84:
                continue  # Caller result stores verified by the full-word comparison.
            if op not in (35, 43, 47) or rs not in bases:
                raise ValueError('unexpected memory operation')
            address = bases[rs] + ((word & 65535) ^ 32768) - 32768
            segment = 0xa0000000 if op == 43 else 0x80000000
            pa = address - segment
            # docs/critical-word.md. Exclude payload, BSS, framebuffer, stack
            # near 0x3fe000, exception vectors and cart telemetry. Require 8 MiB.
            if not (0x200000 <= pa < 0x310000 or 0x600000 <= pa < 0x710000):
                raise ValueError('outside scratch windows')
            accesses.append((i, op, pa))
            if op == 35:
                bases.pop(rt, None)
    return accesses


def guard(layout, words):
    if words != expected(layout):
        raise ValueError('unexpected page program')
    line, prime = layout.target, layout.prime_pa
    second = prime if layout.conflict else line + 8192
    index = 196 if layout.kind == 'a' else 212
    if any((pa & 8191) != index * 16 for pa in (line, second, prime)) or second == line:
        raise ValueError('wrong scratch tags')
    if decode(words) != [
            (3, 47, line), (4, 47, second),
            (10, 43, line), (11, 43, line+8), (12, 43, second), (13, 43, second+8),
            (33, 35, prime), (44, 35, layout.request_pa), (68, 35, layout.other_pa)]:
        raise ValueError('wrong page addresses')


def assemble(layout):
    params = [arg for k, v in layout.parameters().items() for arg in ('--defsym', f'{k}={v}')]
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['mips-linux-gnu-as', '-EB', '-mabi=32', '-march=vr4300',
                        *params, '-o', 'cg.o', restore.HERE/'critical_page.S'],
                       cwd=tmp, check=True)
        subprocess.run(['mips-linux-gnu-objcopy', '-O', 'binary', '-j', '.text',
                        'cg.o', 'cg.bin'], cwd=tmp, check=True)
        words = (Path(tmp)/'cg.bin').read_bytes()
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


PLAN_SHA = '3e6c567c32cb795e89f31a8d0774699390de659c6c34361ece0709bbf61a62ca'


def plan():
    raw = (restore.TABLES/'critical-page-plan.json').read_bytes()
    if sha256(raw).hexdigest() != PLAN_SHA:
        raise ValueError('critical page plan changed')
    return json.loads(raw)


def inventory():
    data = pinned(restore.TABLES/'critical-page.csv', plan()['inventory_sha256'])
    return validate(data, LAYOUTS)


def validate(data, layouts=LAYOUTS):
    result = {row['layout']: row for row in data}
    hashes = {row[k] for row in data for k in ('rom_sha256', 'silent_sha256')}
    if list(result) != list(layouts) or len(result) != len(data) or len(hashes) != 2*len(data):
        raise ValueError('invalid critical page inventory')
    for name, layout in layouts.items():
        row = result[name]
        for key in ('prime_pa', 'request_pa', 'other_pa'):
            if int(row[key], 16) != getattr(layout, key):
                raise ValueError('physical address changed')
        for key in ('group', 'kind', 'offset', 'state', 'pad'):
            if row[key] != str(getattr(layout, key)):
                raise ValueError('layout identity changed')
        if (row['mark'], row['extra']) != ('1', '1'):
            raise ValueError('measured sequence changed')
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
                raise ValueError('critical page ROM hash mismatch')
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
