"""Hold Count and DPC instruction positions fixed while selecting Fill I targets."""
import argparse
import csv
import json
import re
from dataclasses import dataclass
import hashlib
from pathlib import Path
import struct
import subprocess
import tempfile

import restore
from restore_replay import inspect, nested, pinned
from timer_prefix import replay


@dataclass(frozen=True)
class Fill:
    body: str
    first: int
    second: int


OFF = restore.OFFSET - 16
TARGETS = {'none': (0x3000, 0x3020), 'first': (0xe80, 0x3020),
           'second': (0x3000, 0xea0), 'both': (0xe80, 0xea0)}
GRID = {f'{tag}-{arm}': Fill(body, *targets)
        for tag, body in [('g8', 'gap8'), ('g10', 'gap10'), ('d74', 'dp74once'), ('d80', 'dp80once')]
        for arm, targets in TARGETS.items()}
HOLDOUT = {f'{tag}-{arm}': Fill(body, *targets)
           for tag, body in [('g9', 'gap9'), ('g11', 'gap11'), ('d7c', 'dp7conce')]
           for arm, targets in [('reverse', (0xea0, 0xe80)), ('dummy', (0x3020, 0x3000))]}
LAYOUTS = {**GRID, **HOLDOUT}


def fill_words(layout):
    if layout not in LAYOUTS.values():
        raise ValueError('unexpected Fill I target or layout')
    return struct.pack('>4I', 0x3c0b8000, 0xbd740000 | layout.first,
                       0xbd740000 | layout.second, 0)


def assemble(layout):
    words = fill_words(layout)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['mips-linux-gnu-as', '-EB', '-mabi=32', '-march=vr4300',
                        '--defsym', f'FIRST={layout.first}', '--defsym', f'SECOND={layout.second}',
                        '-o', 'fill.o', restore.HERE/'restore_fill.S'], cwd=tmp, check=True)
        subprocess.run(['mips-linux-gnu-objcopy', '-O', 'binary', '-j', '.text',
                        'fill.o', 'fill.bin'], cwd=tmp, check=True)
        if (Path(tmp)/'fill.bin').read_bytes() != words:
            raise ValueError('unexpected Fill I machine words')
    return words + restore.assemble(restore.LAYOUTS[layout.body])


def build(base, layout, code):
    if base[OFF:restore.OFFSET] != bytes(16):
        raise ValueError('setup slots occupied')
    if code != fill_words(layout) + restore.expected(restore.LAYOUTS[layout.body]):
        raise ValueError('setup or measurement changed')
    out = bytearray(base)
    out[OFF:OFF+len(code)] = code
    struct.pack_into('>II', out, 16, *restore.mkz64.compute_cic6102_crc(out))
    return bytes(out)


FROZEN = 'f4bf1406c1b6114de0af532b355ef4942145cb962644a26b3769b6cb8e6353d9'


def inventory():
    rows = pinned(restore.TABLES/'restore-fill.csv', FROZEN)
    result = {r['layout']: r for r in rows}
    if result.keys() != LAYOUTS.keys() or len(rows) != len(LAYOUTS):
        raise ValueError('unexpected fill inventory')
    for name, layout in LAYOUTS.items():
        row = result[name]
        if (int(row['first'], 16), int(row['second'], 16)) != (layout.first, layout.second):
            raise ValueError('fill target mismatch')
    return result


def images(k4, output):
    bases = restore.controls(k4)
    output.mkdir()
    for name, row in inventory().items():
        code = assemble(LAYOUTS[name])
        (output/name).mkdir()
        for profile, base in bases.items():
            data = build(base, LAYOUTS[name], code)
            key = 'silent_sha256' if profile.endswith('-silent') else 'rom_sha256'
            if hashlib.sha256(data).hexdigest() != row[key]:
                raise ValueError('rebuilt image mismatch')
            (output/name/(profile+'.z64')).write_bytes(data)


def pair(name, meta, root, runner, model):
    rows = [replay(runner, root/name/(p+'.z64'), meta[key], model != 'default',
                   silent, warm=True)
            for p, key, silent in zip(restore.PROFILES, ('rom_sha256', 'silent_sha256'),
                                      (False, True))]
    result = inspect(LAYOUTS[name].body, *rows)
    result.update(layout=name, model=model)
    if meta['unit'] == 'Count' and result['digest'] != meta['warm_'+model]:
        raise ValueError(f'{name} {model} Count digest changed')
    return result


def classify(outer, inner):
    """Frozen bins in DPC ticks, earlier visit minus later visit."""
    if outer >= 15:
        if inner >= 15:
            return 'both'
        if abs(inner) <= 3:
            return 'outer'
    if max(abs(outer), abs(inner)) <= 3:
        return 'none'
    return 'outside'


def score(row, meta):
    keys = ('before2011', 'cause2011', 'before', 'cause')
    if any(not re.fullmatch('[0-9a-f]{8}', row[k]) for k in keys):
        raise ValueError('invalid measurement')
    a, b, c, d = (int(row[k], 16) for k in keys)
    if meta['unit'] == 'Count':
        counts = (a, c) == tuple(int(meta['predicted_'+k]) % (1 << 32) for k in ('2011', '2015'))
        causes = all((v >> 15) & 1 == int(meta['ip7']) for v in (b, d))
        return dict(counts=counts, ip7=causes, match=counts and causes)
    first, last = nested((a, b)), nested((c, d))
    outer = first['outer'] - last['outer']
    inner = first['inner'] - last['inner']
    kind = classify(outer, inner)
    return dict(outer=outer, inner=inner, kind=kind, match=kind == meta['predicted_2011'])


def score_set(stream, layouts):
    meta = inventory()
    remaining = {(name, str(i)) for name in layouts for i in range(1, 4)}
    results = []
    for row in csv.DictReader(stream):
        key = row['layout'], row['repeat']
        if key not in remaining or row['rom_sha256'] != meta[key[0]]['rom_sha256']:
            raise ValueError('duplicate, unexpected or unpinned fill capture')
        remaining.remove(key)
        results.append(dict(layout=key[0], repeat=int(key[1]), **score(row, meta[key[0]])))
    if remaining:
        raise ValueError('incomplete fill captures')
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    build_cmd = sub.add_parser('build')
    build_cmd.add_argument('k4', type=Path)
    build_cmd.add_argument('output', type=Path)
    run_cmd = sub.add_parser('replay')
    run_cmd.add_argument('runner', type=Path)
    run_cmd.add_argument('images', type=Path)
    run_cmd.add_argument('model', choices=('default', 'pipeline', 'sample'))
    score_cmd = sub.add_parser('score')
    score_cmd.add_argument('captures', type=argparse.FileType('r'))
    score_cmd.add_argument('--grid-only', action='store_true')
    args = parser.parse_args()
    if args.command == 'build':
        images(args.k4, args.output)
    elif args.command == 'replay':
        runner = args.runner.resolve()
        digest = hashlib.sha256(runner.read_bytes()).hexdigest()
        for name, row in inventory().items():
            result = pair(name, row, args.images, runner, args.model)
            print(json.dumps(dict(result, runner_sha256=digest)), flush=True)
    else:
        rows = score_set(args.captures, GRID if args.grid_only else LAYOUTS)
        for row in rows:
            print(json.dumps(row))
        raise SystemExit(int(any(not r['match'] for r in rows)))


if __name__ == '__main__':
    main()
