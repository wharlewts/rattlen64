"""Diagnose the eight load-free R1 draws and require the qualified replay receipt."""

import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import tempfile

import first_texel
import seeded
from upstream_fill import byte_differences
import verify_seeded

QUALIFICATION = verify_seeded.ROOT / 'docs/validation/seeded-replay.json'
INVERT = bytes(reversed(range(256)))


def digest(data):
    return sha256(data).hexdigest()


def differences(expected, actual):
    common = min(len(expected), len(actual))
    delta = byte_differences(expected[:common], actual[:common])
    result = dict(different_bytes=delta['different_bytes'] + abs(len(expected) - len(actual)))
    if result['different_bytes']:
        start = end = delta.get('first_byte', common)
        while end < common and expected[end] != actual[end]:
            end += 1
        if end == common:
            end = max(len(expected), len(actual))
        result['first_span'] = dict(start=start, end=end, expected=expected[start:end].hex(),
                                    actual=actual[start:end].hex())
    return result


def first_write(initial, actual, inverted):
    """These opaque draws either replace a whole byte or preserve its seed."""
    if len(initial) != len(actual) or len(inverted) != len(actual):
        raise ValueError('RDRAM lengths differ')
    # All eight pinned primitives traverse rows in increasing address order.
    a = int.from_bytes(actual, 'big')
    untouched = a ^ int.from_bytes(inverted, 'big')
    mask = untouched.to_bytes(len(actual), 'big')
    if mask.count(0) + mask.count(255) != len(mask) or (a ^ int.from_bytes(initial, 'big')) & untouched:
        raise ValueError('seed-dependent output or damaged neighbor')
    first = re.search(b'\x00+', mask)
    if not first:
        raise ValueError('no framebuffer writes')
    return first.start(), first.end(), mask.count(0)


def primitive(stream, family):
    """Parse only this panel's single forward draw with terminal SyncFull."""
    if len(stream) % 8 or not stream.endswith(seeded.SYNC):
        raise ValueError('malformed draw stream')
    state = {}
    for offset in range(0, len(stream) - 8, 8):
        word = int.from_bytes(stream[offset:offset+8], 'big')
        opcode = word >> 56 & 63
        if opcode in (0x24, 0x0f):
            rect = opcode == 0x24
            if len(stream) - offset != (24 if rect else 184) or not rect and not word & (1 << 55):
                raise ValueError('expected a single forward draw')
            if 0x2f not in state:
                raise ValueError('missing draw mode')
            cycle = state[0x2f] >> 52 & 3
            if {'copy': 2, '1cycle-textured': 0}[family] != cycle:
                raise ValueError('unexpected cycle type')
            return dict(shape='rectangle' if rect else 'triangle', offset=offset, opcode=opcode,
                        tile=word >> (24 if rect else 48) & 7, state=state)
        if opcode not in (0x3f, 0x3e, 0x3c, 0x39, 0x2d, 0x37, 0x2c, 0x3a, 0x35, 0x32, 0x2f):
            raise ValueError('unexpected load or unsupported command')
        if opcode in (0x35, 0x32):
            state[opcode, word >> 24 & 7] = word
        else:
            state[opcode] = word
    raise ValueError('no draw')


def probe(runner, commands, ram, tex, pixels, stride, start, x, y, info, sample):
    # Keep the first copy span or a single one-cycle pixel.
    right = 4 * (x + len(pixels) // stride)
    clip = (0x2d << 56 | x << 46 | y << 34 | right << 12 | (y+1) << 2).to_bytes(8, 'big')
    offset = info['offset']
    stream = commands[:offset] + clip + commands[offset:]
    stop = start + len(pixels)
    expected = ram[:start] + pixels + ram[stop:]
    clipped = seeded.run(runner, stream, ram, tex)
    if expected != clipped or ram == clipped:
        raise ValueError(f"scissor control failed: {differences(expected, clipped)}")
    # Preserve the other packed nibble when perturbing a 4-bit texture.
    changed = bytearray(tex)
    for tap in sample['taps']:
        pos = tap['tmem_byte']
        if sample['texel_bits'] == 4:
            changed[pos] ^= 15 if tap['u'] % 2 else 240
        else:
            for i in range(sample['texel_bits'] // 8):
                changed[pos+i] ^= 255
    if not sample['taps']:
        changed = tex.translate(INVERT)
    perturbed = seeded.run(runner, stream, ram, changed)
    pixel = pixels[:stride]
    result = perturbed[start:start+len(pixel)]
    if not sample['taps']:
        if perturbed != clipped:
            raise ValueError(f'TMEM perturbation changed load-free FB4: {differences(clipped, perturbed)}')
    elif result == pixel or perturbed != ram[:start] + perturbed[start:stop] + ram[stop:]:
        raise ValueError('unexpected response to TMEM perturbation')
    return dict(clip=clip.hex(), clipped_sha256=digest(clipped), altered_tmem_sha256=digest(changed),
                perturbed_sha256=digest(perturbed), perturbed_pixel=result.hex())


def diagnose(runner, commands, ram, tex, actual, family):
    info = primitive(commands, family)
    state = info.pop('state')
    info.update(family=family)
    inverted = seeded.run(runner, commands, ram.translate(INVERT), tex)
    start, end, count = first_write(ram, actual, inverted)
    image = state[0x3f]
    size = image >> 51 & 3
    # The FB4 copy path writes whole zero bytes, one per span position.
    stride = 2 if size == 2 else 1
    y, x = divmod((start - (image & 0x3ffffff)) // stride, (image >> 32 & 1023) + 1)
    pixel = actual[start:start+stride]
    sample = first_texel.trace(commands[info['offset']:], state, info['tile'], x, y, tex)
    if family == 'copy':
        source = sample['taps'][0]['texel'] if size else 0
        if pixel != source.to_bytes(stride, 'big'):
            raise ValueError('first copy value disagrees with source')
    elif stride == 2:
        if (pixel[-1] & 1) != (sample['coverage_mask'].bit_count() >= 5):
            raise ValueError('visible coverage mismatch')
    pixels = actual[start:end] if family == 'copy' else pixel
    control = probe(runner, commands, ram, tex, pixels, stride, start, x, y, info, sample)
    return dict(**info, written_bytes=count, inverted_output_sha256=digest(inverted),
                first_write=dict(x=x, y=y, start=start, span_end=end, fb_bits=4 << size,
                                 seed=ram[start:start+stride].hex(), pixel=pixel.hex(),
                                 byte_mask='ff' * stride, neighbors=[actual[start-1], actual[end]],
                                 **sample), control=control)


def compare_submission(runner, name, phase, commands, ram, tex, expected):
    """Keep both outputs until we have diagnosed the same submission.

    The qualified seeded.run rejects a TMEM change before returning RDRAM.
    Use the identical CLI here and retain the pinned qualification as a
    separate mandatory check.
    """
    with tempfile.TemporaryDirectory(prefix='draw-') as folder:
        cmd, seed, texture, out = (Path(folder) / key for key in ('cmd', 'ram', 'tex', 'out'))
        cmd.write_bytes(commands)
        seed.write_bytes(ram)
        texture.write_bytes(tex)
        log = subprocess.run([runner, cmd, out, '--report', '--init-rdram', seed,
                              '--init-tmem', texture], capture_output=True, timeout=15, check=True)
        actual = out.read_bytes() if out.exists() else b''
        tmem = out.with_suffix('.tmem')
        logical = tmem.read_bytes() if tmem.exists() else b''
    length = len(commands)
    report = dict(case=name, phase=phase)
    if log.stdout.splitlines() != [f'DP {length} {length} 1'.encode(), b'RDP_REFERENCE_REPLAY_OK']:
        report['submission_error'] = 'missing or invalid DP report'
    if report.get('submission_error') or actual != expected or logical != tex:
        report.update(rdram=differences(expected, actual), tmem=differences(tex, logical))
        raise ValueError(json.dumps(report))
    return actual, dict(current=length, end=length, sync_count=1, rdram_bytes=len(actual),
                        tmem_bytes=len(logical), rdram_sha256=digest(actual), tmem_sha256=digest(logical))


def replay_case(runner, folder, case):
    name = case['case']
    commands = (folder / (name + '.dpc')).read_bytes()
    ram, raw, expected = (gzip.decompress((folder / (name + ext)).read_bytes())
                          for ext in ('.init_rdram.gz', '.init_tmem.gz', '.rdram.gz'))
    for label, data in (('commands', commands), ('init_rdram', ram), ('init_tmem', raw),
                        ('expected_rdram', expected)):
        if digest(data) != case[label + '_sha256']:
            raise ValueError(f'{name}: corrupt {label}')
    tex = seeded.logical_tmem(raw)
    compare_submission(runner, name, 'seed', seeded.SYNC, ram, tex, ram)
    actual, submission = compare_submission(runner, name, 'draw', commands, ram, tex, expected)
    row = dict(**case, logical_tmem_sha256=digest(tex), submission=submission,
               changed_bytes=byte_differences(ram, actual)['different_bytes'],
               **differences(expected, actual))
    row.update(diagnose(runner, commands, ram, tex, actual, case['family']))
    return row


def identity(runner):
    ident = verify_seeded.identity(runner)
    qualification = QUALIFICATION.read_bytes()
    if digest(qualification) != 'f73c93d74f10209966e213cfef9fd3be0b7073a0ff3be6d15f64e218f94200e8':
        raise ValueError('unexpected qualification receipt')
    verify_seeded.compare(json.loads(qualification)['identity'], ident)
    cleanroom = verify_seeded.ROOT / 'tools/verify_cleanroom'
    sources = [Path(__file__), Path(first_texel.__file__),
               cleanroom / 'replay_core.py', cleanroom / 'audit_proofs.py']
    return dict(**ident, qualification_sha256=digest(qualification),
                diagnostics={p.name: digest(p.read_bytes()) for p in sources})


def replay(runner, folder):
    before = identity(runner)
    manifest = json.loads((seeded.HERE / 'upstream-texture.json').read_text())
    seeded.check_cases(manifest['cases'])
    rows = []
    for case in manifest['cases']:
        rows.append(replay_case(runner, folder, case))
    counts = Counter(row['family'] + '/' + row['shape'] for row in rows)
    if counts != {'copy/rectangle': 1, 'copy/triangle': 3,
                  '1cycle-textured/rectangle': 2, '1cycle-textured/triangle': 2}:
        raise ValueError('unexpected draw inventory')
    # Re-run the complete gate after the detailed comparison so a pixel
    # mismatch is reported with the offending span before aggregate checks.
    full = verify_seeded.replay(runner, folder)
    verify_seeded.compare(json.loads(QUALIFICATION.read_bytes()), full)
    verify_seeded.compare(before, identity(runner))
    return dict(identity=before, mode='default', revision=manifest['revision'],
                angrylion_revision=manifest['angrylion_revision'], counts=counts,
                fill=full['fill']['totals'], transfers=full['transfers']['passed'], cases=rows)


def unique_keys(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError('duplicate receipt key')
    return obj


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runner', type=Path)
    parser.add_argument('cases', type=Path)
    parser.add_argument('--check', type=Path, help='compare with an earlier draw receipt')
    args = parser.parse_args()
    try:
        report = replay(args.runner.resolve(), args.cases)
        if args.check:
            verify_seeded.compare(json.loads(args.check.read_text(), object_pairs_hook=unique_keys), report)
            print('Draw receipt verified')
        else:
            print(json.dumps(report, indent=2))
    except ValueError as exc:
        parser.exit(1, f'{exc}\n')
