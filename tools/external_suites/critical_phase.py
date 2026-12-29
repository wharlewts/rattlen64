"""Phase marker and loop length controls for same-set clean LW intervals."""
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
class Phase:
    kind: str
    offset: int
    conflict: bool

    @property
    def marked(self):
        return self.kind not in ('u', 'v')

    @property
    def extra(self):
        return self.kind != 'l'

    def base(self):
        if self not in LAYOUTS.values():
            raise ValueError('unknown phase layout')
        target = cw.B if self.kind in ('v', 'b') else cw.A
        return cw.Layout(target, self.offset, self.conflict, 0)

    def parameters(self):
        return dict(self.base().parameters(), MARK=int(self.marked), EXTRA=int(self.extra),
                    PAD=int(self.kind == 'p'))


LAYOUTS = {f'cp-{kind}{offset}-{state}': Phase(kind, offset, state == 'miss')
           for kind in 'lumpvb' for state in ('hot', 'miss')
           if kind not in ('l', 'p') or state == 'hot' for offset in (0, 8)}


def expected(layout):
    """Start from independently encoded unpadded words and apply the reviewed differences."""
    words = list(cw.BLOCK.unpack(cw.expected(layout.base())))
    words[35] = 0x004d1025  # prime error OR into v0
    words[46] = 0x004a1025  # requested word error OR into v0
    if layout.marked:
        words[41:43] = [0x400d4800, 0x400e4800]
        words[47:54] = [0x01a96823, 0x400b4800, 0x01c97023, 0x39ce0001,
                        0x032ec825, 0x000d5042, 0x032ac825]
        words[55] = 0x030dc021
        if layout.kind == 'p':
            words[48], words[49] = words[49], words[48]
    if layout.extra:
        words[61] = 0x1500ffe1  # BNE to dc0
        words[66] = 0x1000ffd4  # BEQ to da0
        words.insert(60, 0)
        words.pop()
    return cw.BLOCK.pack(*words)


def guard(layout, words):
    if words != expected(layout):
        raise ValueError('unexpected phase program')
    base = cw.expected(layout.base())
    cw.guard(layout.base(), base)
    old = cw.BLOCK.unpack(base)
    new = cw.BLOCK.unpack(words)
    if new[:32] != old[:32] or [x for x in new if x >> 26 >= 0x20] != [
            x for x in old if x >> 26 >= 0x20]:
        raise ValueError('setup or memory operations changed')


def assemble(layout):
    params = [arg for k, v in layout.parameters().items() for arg in ('--defsym', f'{k}={v}')]
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['mips-linux-gnu-as', '-EB', '-mabi=32', '-march=vr4300',
                        *params, '-o', 'cp.o', restore.HERE/'critical_phase.S'],
                       cwd=tmp, check=True)
        subprocess.run(['mips-linux-gnu-objcopy', '-O', 'binary', '-j', '.text',
                        'cp.o', 'cp.bin'], cwd=tmp, check=True)
        words = (Path(tmp)/'cp.bin').read_bytes()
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


PLAN_SHA = '7f85f1b1e96120525ac868de0bb574900fd3d27e1c30ed8f74a927ec4ed57454'


def plan():
    raw = (restore.TABLES/'critical-phase-plan.json').read_bytes()
    if sha256(raw).hexdigest() != PLAN_SHA:
        raise ValueError('critical phase plan changed')
    return json.loads(raw)


def inventory():
    data = pinned(restore.TABLES/'critical-phase.csv', plan()['inventory_sha256'])
    result = {row['layout']: row for row in data}
    hashes = {row[k] for row in data for k in ('rom_sha256', 'silent_sha256')}
    if list(result) != list(LAYOUTS) or len(result) != len(data) or len(hashes) != 2*len(data):
        raise ValueError('invalid critical phase inventory')
    for name, layout in LAYOUTS.items():
        p = layout.parameters()
        row = result[name]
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
                raise ValueError('critical phase ROM hash mismatch')
            (output/name/(profile+'.z64')).write_bytes(rom)


def inspect(layout, records, pipeline):
    if len(records) != 2 or any(len(r) != len(KEYS) for r in records):
        raise ValueError('incomplete observer pair')
    differences = []
    for key, a, b in zip(KEYS, *records):
        if a != b:
            if not layout.conflict or key not in ((2011, 0), (2015, 0)):
                raise ValueError(f'unexpected observer difference at {key}')
            differences.append(key)
    samples = []
    for sequence in records:
        pairs = dict(zip(KEYS, sequence))
        for case in (2011, 2015):
            total, ones = pairs[case, 0]
            marker, data = pairs[case, 1]
            # The legacy emulator advances Count on every instruction. A
            # marked triple there should trigger the deliberately retained error mask.
            negative = layout.marked and not pipeline
            if not total or data or marker != (3 if negative else 0):
                raise ValueError(f'unexpected interval or error mask at {case}')
            if ones > cw.ITERATIONS or (not layout.marked and ones) or (negative and ones != cw.ITERATIONS):
                raise ValueError('invalid emulator phase tally')
            samples.append([total, ones, marker, data])
    return dict(samples=samples, observer_differences=differences)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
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
        images(args.k4, args.output)
        return
    runner = args.runner.resolve()
    digest = sha256(runner.read_bytes()).hexdigest()
    for name, row in inventory().items():
        records = [replay(runner, args.images/name/(profile+'.z64'), row[key],
                          args.pipeline, i == 1, warm=True)
                   for i, (profile, key) in enumerate(zip(restore.PROFILES, ('rom_sha256', 'silent_sha256')))]
        result = inspect(LAYOUTS[name], records, args.pipeline)
        print(json.dumps(dict(result, layout=name, pipeline=args.pipeline, runner_sha256=digest)),
              flush=True)


if __name__ == '__main__':
    main()
