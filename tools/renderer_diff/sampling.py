"""Compare the frozen 72-case R2 panel and reduce corrected sampling pixels.

The sampling gate requires 56 exact images. The 16 combiner measurements
remain independent and visible, including their first differing bytes.
"""

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
import subprocess
import zlib

from draws import digest, unique_keys
from sampling_trace import reduce_pixel
import seeded
from seeded import HERE, byte_differences
import transfers
import verify_seeded

MANIFEST = HERE / 'upstream-sampling.json'
MANIFEST_SHA = '630558fd8ace01bd9586a7d1a04ae430a22f2e9fd96d4f1ced120b1a5df64fcd'
BASELINE_SHA = '1aa4f00c3209db8309646cb00ec14d2b3313074c936ec8d9003a4705a20d3b91'
FAMILIES = {
    'tex-rect': 'copy', 'copy-16bpp-fb16': 'copy', 'copy-16bpp-fb4': 'copy',
    'copy-8bpp-fb8': 'copy', 'tex-rect-i8': 'I8',
    'interpolation-color-texture-rgba4': 'interpolation',
    'texture-convert-1cycle-RGBAplain': 'conversion',
    'combiner-1cycle': 'combiner-1cycle', 'combiner-2cycle': 'combiner-2cycle',
}
NAMES = {f'{suite}-{i}': family for suite, family in FAMILIES.items() for i in range(8)}


def load_manifest():
    raw = MANIFEST.read_bytes()
    doc = json.loads(raw, object_pairs_hook=unique_keys)
    if (digest(raw) != MANIFEST_SHA or set(doc['inputs']) != set(NAMES)
            or doc['revision'] != seeded.REVISION or doc['angrylion_revision'] != seeded.ANGRYLION_REVISION):
        raise ValueError('wrong frozen panel or reference revisions')
    return doc


def identity(baseline, candidate):
    if digest(baseline.read_bytes()) != BASELINE_SHA:
        raise ValueError('wrong baseline runner')
    tools = ['sampling.py', 'sampling_trace.py', 'first_texel.py', 'draws.py', 'transfers.py',
             'upstream-sampling.json', '../verify_cleanroom/replay_core.py',
             '../verify_cleanroom/audit_proofs.py']
    return dict(**verify_seeded.identity(candidate), baseline_sha256=BASELINE_SHA,
                diagnostics={name: digest((HERE / name).read_bytes()) for name in tools})


def samples():
    # A white one-pixel triangle with clipped coverage. Each quarter
    # scanline contributes two samples. RGBA16 stores the top bit of n - 1.
    for right, bottom, px in ((4, 1, 'fffe'), (4, 2, 'fffe'), (4, 3, 'ffff'), (2, 4, 'fffe'), (3, 4, 'ffff')):
        header = bytes.fromhex(f'3f10000700100000 3c887f1088fcf279 2d0000000000{right}00{bottom} '
                               '3500020000000000 320000000000c00c 2f002cf000000000')
        tri = bytes.fromhex('0f80000400040000 0001000000000000 0000000000000000 0001000000000000')
        stream = header + tri + bytes(144) + seeded.SYNC
        yield f'clip-{right}-{bottom}', stream, bytes([255])*4096, bytes.fromhex(px)
    # Isolate the red output channel. The second texel is black and the
    # third is red. The 1.75 limit clamps to 1.0 only at the threshold.
    for name, s, t, mode, addr, px in (
            ('before-limit', 48, 0, 0, 4, 128), ('at-limit', 56, 0, 0, 4, 0),
            ('row-carry', 0, 255*32+16, 10, 2048, 128), ('row-mask', 0, 256*32, 10, 0, 255),
            ('row-wrap', 0, 511*32+16, 9, 0, 128)):
        cmds = bytes.fromhex(f'3f08000700100000 3c887f1088fcf279 2d00000000004004 '
                             f'35100200{mode<<14:08x} 320000000000700c 2f002cf000000000 '
                             f'2400400400000000 {s:04x}{t:04x}00000000') + seeded.SYNC
        tex = bytearray(4096)
        tex[addr] = 0xf8
        yield name, cmds, tex, bytes([px])


def control(runner, name, commands, tex, pixel):
    offset = transfers.BASE
    expected = bytearray(transfers.SEED)
    expected[offset:offset+len(pixel)] = pixel
    actual, submission = submit(runner, commands, transfers.SEED, tex, expected)
    if actual != expected:
        raise ValueError(f'{name} failed: {submission}')
    return dict(name=name, pixel=pixel.hex(), commands_sha256=digest(commands), submission=submission)


def read_case(root, name, hashes):
    log = (root / (name + '.log')).read_bytes()
    suite = name.rsplit('-', 1)[0].encode()
    running = [line for line in log.splitlines() if b'Running suite:' in line]
    if (running != [b'[INFO]: Running suite: ' + suite] or log.count(b'====== PASSED ======') != 1
            or b'====== FAILED' in log):
        raise ValueError('missing upstream agreement')
    cmd = (root / (name + '.dpc')).read_bytes()
    ram, raw, expected = (gzip.decompress((root / f'{name}.{kind}.gz').read_bytes())
                          for kind in ('init_rdram', 'init_tmem', 'rdram'))
    found = dict(dpc=digest(cmd), init_rdram=digest(ram), init_tmem=digest(raw), rdram=digest(expected))
    if found != hashes or len(ram) != 4 << 20 or len(expected) != 4 << 20:
        raise ValueError('capture identity or length mismatch')
    return cmd, ram, seeded.logical_tmem(raw), expected, digest(log)


def submit(runner, stream, ram, tex, expected):
    report = {}
    data = seeded.run(runner, stream, ram, tex, receipt=report)
    report.update(byte_differences(expected, data))
    return data, report


def measure(runners, root, name, hashes):
    commands, ram, tex, expected, log = read_case(root, name, hashes)
    images = []
    row = dict(case=name, family=NAMES[name], upstream_log_sha256=log,
               expected_rdram_sha256=hashes['rdram'], logical_tmem_sha256=digest(tex))
    for label, runner in zip(('baseline', 'candidate'), runners, strict=True):
        initial = seeded.run(runner, seeded.SYNC, ram, tex, receipt={})
        if initial != ram:
            raise ValueError(f'{label} changed sync-only RDRAM')
        data, row[label] = submit(runner, commands, ram, tex, expected)
        images.append(data)
    row['status'] = 'mismatch' if row['candidate']['different_bytes'] else 'pass'
    if row['status'] == 'pass' and row['baseline']['different_bytes'] and not name.startswith('combiner'):
        first = row['baseline']['first_byte']
        row['reduction'] = reduce_pixel(runners, commands, ram, tex, images, first)
        # Also preserve a trailing coverage-only error if present.
        last = len(expected) - 1 - byte_differences(expected[::-1], images[0][::-1])['first_byte']
        if (last > first + 1 and last % 2 and name.startswith(('interpolation-', 'texture-convert-'))
                and images[0][last] ^ expected[last] == 1 and images[0][last-1] == expected[last-1]):
            row['last_coverage'] = reduce_pixel(runners, commands, ram, tex, images, last)
    return row


def score(rows):
    if len(rows) != len(NAMES) or {row['case']: row['family'] for row in rows} != NAMES:
        raise ValueError('missing, repeated or relabeled sampling case')
    summary = {}
    for family, total in Counter(NAMES.values()).items():
        group = [r for r in rows if r['family'] == family]
        summary[family] = dict(total=total, blocked=sum(r['status'] == 'blocked' for r in group),
                               baseline=sum(r.get('baseline', {}).get('different_bytes') == 0 for r in group),
                               candidate=sum(r['status'] == 'pass' for r in group))
    sampling = sum(g['candidate'] for f, g in summary.items() if not f.startswith('combiner'))
    combiner = sum(g['candidate'] for f, g in summary.items() if f.startswith('combiner'))
    blocked = [r['case'] for r in rows if r['status'] == 'blocked']
    return dict(families=summary, sampling=sampling, combiner=combiner, blocked=blocked,
                sampling_gate='pass' if sampling == 56 and not blocked else 'open')


def panel(runners, root, inputs):
    rows = []
    for name, hashes in sorted(inputs.items()):
        try:
            rows.append(measure(runners, root, name, hashes))
        except (OSError, EOFError, zlib.error, ValueError, subprocess.SubprocessError) as exc:
            # Never serialize host paths, runner stderr or the contents of a bad input.
            if isinstance(exc, subprocess.SubprocessError):
                reason = 'runner_error'
            elif isinstance(exc, ValueError):
                reason = 'invalid_submission'
            else:
                reason = 'unavailable_input'
            rows.append(dict(case=name, family=NAMES[name], status='blocked', reason=reason))
    return dict(totals=score(rows), rows=rows)


def replay(baseline, candidate, root):
    before = identity(baseline, candidate)
    manifest = load_manifest()
    axes = [transfers.rectangle(candidate, op) for op in (0x24, 0x25)]
    controls = [control(candidate, *sample) for sample in samples()]
    report = panel((baseline, candidate), root, manifest['inputs'])
    verify_seeded.compare(before, identity(baseline, candidate))
    return dict(identity=before, mode='default', revision=manifest['revision'],
                angrylion_revision=manifest['angrylion_revision'], axes=axes, controls=controls, **report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('captures', type=Path)
    parser.add_argument('--check', type=Path, help='require exact receipt equality')
    args = parser.parse_args()
    try:
        result = replay(args.baseline.resolve(), args.candidate.resolve(), args.captures)
        if args.check:
            if result['totals']['blocked']:
                raise ValueError('blocked captures: ' + ', '.join(result['totals']['blocked']))
            verify_seeded.compare(json.loads(args.check.read_text(), object_pairs_hook=unique_keys), result)
            print('Sampling receipt verified')
        else:
            print(json.dumps(result, indent=2))
        if result['totals']['sampling_gate'] != 'pass':
            raise SystemExit(1)
    except ValueError as error:
        parser.exit(1, f'{error}\n')
