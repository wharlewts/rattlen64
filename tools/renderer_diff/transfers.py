"""Recheck R1, retain individual transfer submissions and diagnose swapped axes."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

import draws
import seeded
import verify_seeded

DRAW_RECEIPT = verify_seeded.ROOT / 'docs/validation/seeded-draws.json'
DRAW_SHA256 = '804e00c211b10231b21df14c7f920e01b4a9a4afb280e2389f73e1579663012f'
BASE = 0x100000
PITCH = 8
# Compact logical memories from flip_oracle.cpp. Both renderers agreed on
# every byte. Outside the three four-byte spans RDRAM must remain 0xee.
TEXTURE = bytes.fromhex('0843108518c721094a53529539cf42116b5b739d7bdf8421ad6bb5ad9ce7a529') + bytes(4064)
SEED = b'\xee' * (4 << 20)
VECTORS = {
    0x24: ('08101821', '39424a52', '6b737b84'),
    0x25: ('08396b9c', '104273a5', '184a7bad'),
}


def digest(data):
    return sha256(data).hexdigest()


def identity(runner):
    qualified = draws.identity(runner)
    if digest(DRAW_RECEIPT.read_bytes()) != DRAW_SHA256:
        raise ValueError('unexpected draw receipt')
    verify_seeded.compare(json.loads(DRAW_RECEIPT.read_bytes())['identity'], qualified)
    return dict(**qualified, draws_sha256=DRAW_SHA256,
                oracle_source_sha256=digest((seeded.HERE / 'flip_oracle.cpp').read_bytes()),
                transfers_source_sha256=digest(Path(__file__).read_bytes()))


def transfer(runner, case, ram):
    commands = bytes.fromhex(case['commands']) + seeded.SYNC
    submission = {}
    actual = seeded.run(runner, commands, ram, bytes(4096), expected_tmem=case['tmem_sha256'],
                        receipt=submission)
    if actual != ram:
        raise ValueError(f"{case['case']}: changed source RAM {draws.differences(ram, actual)}")
    return dict(case=case['case'], commands_sha256=digest(commands),
                expected_tmem_sha256=case['tmem_sha256'], submission=submission)


def boundary(runner, ram):
    # Place 16 sequential bytes at TMEM word 511, spanning the 4 KiB boundary.
    # SyncLoad before LoadTile, then SyncFull. Keep both untouched guards nonzero.
    commands = bytes.fromhex('3d10000700200000 351005ff00000000 2600000000000000 '
                             '340000000001c000') + seeded.SYNC
    initial = b'\xbb' * 4096
    expected = bytes(range(8, 16)) + initial[8:-8] + bytes(range(8))
    submission = {}
    actual = seeded.run(runner, commands, ram, initial, expected_tmem=digest(expected),
                        receipt=submission)
    if actual != ram:
        raise ValueError('boundary transfer changed source RAM')
    return dict(commands=commands.hex(), initial_tmem_sha256=digest(initial),
                expected_tmem_sha256=digest(expected), submission=submission)


def vector(opcode):
    commands = bytes.fromhex('3f08000700100000 3c887f1088fcf279 2d00000000020020 '
                             '3510020000000000 320000000000c00c 2f002cf000000000 '
                             f'{opcode:02x}01000c00000000 0000000004000400') + seeded.SYNC
    expected = bytearray(SEED)
    for y, row in enumerate(VECTORS[opcode]):
        addr = BASE + y * PITCH
        expected[addr:addr + 4] = bytes.fromhex(row)
    return commands, bytes(expected)


def rectangle(runner, opcode):
    commands, expected = vector(opcode)
    try:
        actual, submission = draws.compare_submission(
            runner, f'{opcode:#04x}', 'draw', commands, SEED, TEXTURE, expected)
    except ValueError as exc:
        # Preserve the entire joint diagnostic, even when TMEM also differs.
        report = json.loads(str(exc))
        first = report['rdram'].get('first_span')
        if not first:
            raise
        pos = first['start']
        y, x = divmod(pos - BASE, PITCH)
        location = f'pixel ({x},{y})' if 0 <= y < 3 and x < 4 else f'guard byte {pos}'
        raise ValueError(f'{opcode:#04x} first incorrect {location}: {exc}') from exc
    return dict(opcode=opcode, commands=commands.hex(), commands_sha256=digest(commands),
                expected_rdram_sha256=digest(expected), submission=submission,
                horizontal=actual[BASE:BASE+4].hex(), vertical=actual[BASE:BASE+3*PITCH:PITCH].hex())


def replay(runner, folder):
    before = identity(runner)
    verify_seeded.compare(json.loads(DRAW_RECEIPT.read_bytes()), draws.replay(runner, folder))
    manifest = json.loads((seeded.HERE / 'upstream-loads.json').read_text())
    ram = bytearray(4 << 20)
    ram[0x200000:0x240000] = bytes(range(256)) * 1024
    rows = [transfer(runner, case, ram) for case in manifest['cases']]
    wrap = boundary(runner, ram)
    sync = {}
    if seeded.run(runner, seeded.SYNC, SEED, TEXTURE, receipt=sync) != SEED:
        raise ValueError('rectangle seed transport failed')
    axes = [rectangle(runner, opcode) for opcode in (0x24, 0x25)]
    verify_seeded.compare(before, identity(runner))
    return dict(identity=before, mode='default', revision=manifest['revision'],
                angrylion_revision=manifest['angrylion_revision'], initial_rdram_sha256=digest(ram),
                initial_tmem_sha256=digest(bytes(4096)), transfers=rows, boundary=wrap,
                rectangle_seed=sync, rectangles=axes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runner', type=Path)
    parser.add_argument('cases', type=Path)
    parser.add_argument('--check', type=Path)
    args = parser.parse_args()
    try:
        report = replay(args.runner.resolve(), args.cases)
        if args.check:
            verify_seeded.compare(json.loads(args.check.read_text(), object_pairs_hook=draws.unique_keys), report)
            print('Transfer and rectangle receipt verified')
        else:
            print(json.dumps(report, indent=2))
    except ValueError as exc:
        parser.exit(1, f'{exc}\n')
