"""Build and replay guarded VI mode probes."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import tempfile

import critical_page as cg
import critical_word as cw
import restore
from restore_replay import pinned
from timer_prefix import KEYS, replay


@dataclass(frozen=True)
class Layout:
    state: str
    mode: str
    request_pa = 0x200c40
    other_pa = 0x200c48

    @property
    def conflict(self):
        return self.state != 'hot'

    @property
    def mode_bits(self):
        return {'active': 2, 'blank': 0}[self.mode]

    @property
    def prime_pa(self):
        return self.page().prime_pa

    def page(self):
        if self not in LAYOUTS.values():
            raise ValueError('unknown VI layout')
        return cg.LAYOUTS['cg-a0-'+self.state]

    def parameters(self):
        return dict(self.page().parameters(), TOGGLE=2 ^ self.mode_bits)


LAYOUTS = {f'cv-a0-{state}-{mode}': Layout(state, mode)
           for state in ('hot', 'x13', 'x20') for mode in ('active', 'blank')}


def expected(layout):
    """Preserve the exact page measurement, including warmup and loop branches."""
    words = list(cw.BLOCK.unpack(cg.expected(layout.page())))
    toggle = 2 if layout.mode == 'blank' else 0
    words[20:24] = [0x3c09a440, 0x8d2a0000, 0x10000052, 0]
    words[81:] = [
        0x00005010, 0x00005812, 0x0560000e, 0x3c09a440, 0x8d2c0000,
        0x394d0000 | toggle, 0x018d6026, 0xad2a0000, 0x0000000f, 0x8d2d0000,
        0x318c030f, 0x01aa6826, 0x31ad030f, 0x000c6400, 0x000d6d00,
        0x016c5825, 0x016d5825, 0x030bc025,
        *words[81:87],
        0x314b030f, 0x396b020e, 0x15600009, 0x3c0b8000,
        0x394b0000 | toggle, 0xad2b0000, 0x0000000f, 0x8d2c0000, 0,
        0x018b5826, 0x316b000f, 0x000b5b00, 0x01400011, 0x1000ffa1, 0x01600013,
    ]
    return cw.BLOCK.pack(*words)


def guard(layout, words):
    if words != expected(layout):
        raise ValueError('unexpected VI program')
    old = cg.expected(layout.page())
    cg.guard(layout.page(), old)
    ops = cw.BLOCK.unpack(words)
    page = cw.BLOCK.unpack(old)
    if ops[:20] != page[:20] or ops[24:81] != page[24:81] or ops[99:105] != page[81:87]:
        raise ValueError('setup, loop or caller result sequence changed')
    branches = {i: i+1+((w & 65535) ^ 32768)-32768 for i, w in enumerate(ops) if w >> 26 in (1, 4, 5)}
    if branches != {22: 105, 74: 32, 76: 81, 79: 24, 83: 98, 107: 117, 118: 24}:
        raise ValueError('unexpected branch target')
    mmio = []
    for i in [*range(20, 24), *range(81, 99), *range(105, 120)]:
        w = ops[i]
        if w >> 26 >= 32:
            if (w >> 21) & 31 != 9 or w & 65535:
                raise ValueError('unexpected VI address')
            mmio.append((i, w >> 26))
    if ops[20] != ops[84] or ops[20] != 0x3c09a440 or mmio != [
            (21, 35), (85, 35), (88, 43), (90, 35), (110, 43), (112, 35)]:
        raise ValueError('unexpected VI accesses')


def assemble(layout):
    params = [arg for k, v in layout.parameters().items() for arg in ('--defsym', f'{k}={v}')]
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['mips-linux-gnu-as', '-EB', '-mabi=32', '-march=vr4300',
                        *params, '-o', 'cv.o', restore.HERE/'critical_vi.S'],
                       cwd=tmp, check=True)
        subprocess.run(['mips-linux-gnu-objcopy', '-O', 'binary', '-j', '.text',
                        'cv.o', 'cv.bin'], cwd=tmp, check=True)
        words = (Path(tmp)/'cv.bin').read_bytes()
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


INVENTORY_SHA = '58434c1a8db603ba41dba3b479decc93dd6be9de851bb21846987b2ab6fa0490'


def inventory():
    data = pinned(restore.TABLES/'critical-vi.csv', INVENTORY_SHA)
    result = {row['layout']: row for row in data}
    hashes = {row[k] for row in data for k in ('rom_sha256', 'silent_sha256')}
    if list(result) != list(LAYOUTS) or len(result) != len(data) or len(hashes) != 2*len(data):
        raise ValueError('invalid VI inventory')
    for name, layout in LAYOUTS.items():
        row = result[name]
        for key in ('prime_pa', 'request_pa', 'other_pa'):
            if int(row[key], 16) != getattr(layout, key):
                raise ValueError('physical address changed')
        for key in ('state', 'mode', 'mode_bits'):
            if row[key] != str(getattr(layout, key)):
                raise ValueError('layout identity changed')
        if row['words_sha256'] != sha256(expected(layout)).hexdigest():
            raise ValueError('instruction hash changed')
    return result


def readback(tally):
    """The upper flags encode masked XOR against requested mode or saved CTRL."""
    return dict(ones=tally & 4095, skipped=bool(tally >> 31),
                setup=(tally >> 12) & 15, end=(tally >> 16) & 0x30f,
                restore=(tally >> 20) & 0x30f)


def diagnostic(layout, records, pipeline):
    if len(records) != 2 or any(len(r) != len(KEYS) for r in records):
        raise ValueError('incomplete observer pair')
    samples, measured, unexpected = [], [], []
    for i, seq in enumerate(records):
        values = dict(zip(KEYS, seq))
        for visit in (2011, 2015):
            total, raw = values[visit, 0]
            marker, data = values[visit, 1]
            if not total or data or marker != (0 if pipeline else 3):
                raise ValueError(f'bad total or masks at {visit}')
            # Silent lacks VI initialization. It must skip both writes.
            if (raw >> 12) != (0x80000 if i else 0) or (raw & 4095) > cw.ITERATIONS:
                raise ValueError(f'VI or tally failure at {visit} profile {i}: {readback(raw)}')
            samples.append([total, raw, marker, data])
    for key, a, b in zip(KEYS, *records):
        if a == b:
            continue
        if key in ((2011, 0), (2015, 0)) and (layout.conflict or a == (b[0], b[1] & 4095)):
            measured.append(key)
        else:
            unexpected.append([key, a, b])
    return dict(samples=samples, observer_differences=measured, unresolved=unexpected)


def inspect(layout, records, pipeline):
    result = diagnostic(layout, records, pipeline)
    if result['unresolved']:
        raise ValueError(f"unexpected observer differences {result['unresolved']}")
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
                raise ValueError('VI ROM hash mismatch')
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
