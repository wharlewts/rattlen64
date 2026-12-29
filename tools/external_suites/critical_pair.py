"""Build and replay paired Count sums around clean dependent LW instructions."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import tempfile

import critical_phase as cp
from critical_phase import inspect
import critical_word as cw
import restore
from restore_replay import pinned
from timer_prefix import replay


@dataclass(frozen=True)
class Phase(cp.Phase):
    def base(self):
        if self not in LAYOUTS.values():
            raise ValueError('unknown paired Count layout')
        return cw.Layout(cw.B if self.kind == 'b' else cw.A, self.offset, self.conflict, 0)


LAYOUTS = {f'cq-{kind}{offset}-{state}': Phase(kind, offset, state == 'miss')
           for kind in 'apb' for state in ('hot', 'miss') for offset in (0, 8)}


def expected(layout):
    """Preserve the phase control setup, prime, first triple and dependent LW."""
    words = list(cw.BLOCK.unpack(cp.expected(layout)))
    ends = [0x400b4800, 0x400c4800, 0x400a4800]
    ends.insert(0 if layout.kind == 'p' else 3, 0)
    words[47:60] = [
        0x01c97023, *ends,                              # dfc..e0c
        0x39ce0001, 0x032ec825, 0x01a97023, 0x030ec021,
        0x000e7042, 0x032ec825, 0x014b7023, 0x39ce0001,
        0x032ec825, 0x018b7023, 0x000e7042, 0x032ec825,
        0x012d4821, 0x016c5821, 0x01697023, 0x01ee7821,  # e40..e4c
        0x8cac0000 | layout.parameters()['OTHER'], 0, 0x01876026, 0x004c1025,
    ]
    words[74] = 0x1500ffd5  # e68 BNE to dc0
    words[79] = 0x1000ffc8  # e7c BEQ to da0
    return cw.BLOCK.pack(*words[:-12])


def guard(layout, words):
    if words != expected(layout):
        raise ValueError('unexpected paired Count program')
    reference = cp.expected(layout)
    cp.guard(layout, reference)
    old, new = cw.BLOCK.unpack(reference), cw.BLOCK.unpack(words)
    if old[:47] != new[:47] or [w for w in old if w >> 26 >= 0x20] != [
            w for w in new if w >> 26 >= 0x20]:
        raise ValueError('setup or memory operations changed')


def assemble(layout):
    params = [arg for k, v in layout.parameters().items() for arg in ('--defsym', f'{k}={v}')]
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['mips-linux-gnu-as', '-EB', '-mabi=32', '-march=vr4300',
                        *params, '-o', 'cq.o', restore.HERE/'critical_pair.S'],
                       cwd=tmp, check=True)
        subprocess.run(['mips-linux-gnu-objcopy', '-O', 'binary', '-j', '.text',
                        'cq.o', 'cq.bin'], cwd=tmp, check=True)
        words = (Path(tmp)/'cq.bin').read_bytes()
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


PLAN_SHA = '42677dfc188092bcfdf8158ac7c993072c0fa953e74dbaa99eb15a265989bcd5'


def plan():
    raw = (restore.TABLES/'critical-pair-plan.json').read_bytes()
    if sha256(raw).hexdigest() != PLAN_SHA:
        raise ValueError('critical pair plan changed')
    return json.loads(raw)


def inventory():
    data = pinned(restore.TABLES/'critical-pair.csv', plan()['inventory_sha256'])
    result = {row['layout']: row for row in data}
    hashes = {row[k] for row in data for k in ('rom_sha256', 'silent_sha256')}
    if list(result) != list(LAYOUTS) or len(result) != len(data) or len(hashes) != 2*len(data):
        raise ValueError('invalid critical pair inventory')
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
                raise ValueError('critical pair ROM hash mismatch')
            (output/name/(profile+'.z64')).write_bytes(rom)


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
