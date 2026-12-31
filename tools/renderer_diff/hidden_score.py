"""Replay all frozen RDP draws and transfers, including independent hidden RAM."""

import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import tempfile

from draws import digest, unique_keys
import hidden_oracle as oracle
import sampling
import seeded
import verify_seeded

KINDS = ('rdram', 'tmem', 'hidden')
FAMILIES = ('fill', 'copy', 'tex-rect', 'rasterization', 'interpolation', 'combiner-1cycle',
            'combiner-2cycle', 'blender', 'coverage', 'color-on-coverage', 'depth',
            'texture-load', 'texture-convert')


def identity(root, runner, core_sha, runner_sha):
    core = verify_seeded.tree_digest(root / 'crates')
    binary = digest(runner.read_bytes())
    if core != core_sha or binary != runner_sha:
        raise ValueError('candidate source or binary differs from requested digest')
    replay = root / 'tools/renderer_diff/replay'
    src = [replay / 'Rattle.json', replay / 'src/main.rt']
    helpers = ('hidden_score.py', 'hidden_oracle.py', 'seeded.py', 'upstream_fill.py',
               'draws.py', 'sampling.py', 'verify_seeded.py', '../verify_cleanroom/replay_core.py')
    return dict(crates_sha256=core, runner_sha256=binary, inventory_sha256=oracle.INVENTORY_SHA,
                manifest_sha256=oracle.MANIFEST_SHA,
                replay={str(p.relative_to(replay)): digest(p.read_bytes()) for p in src},
                diagnostics={key: digest((oracle.HERE / key).read_bytes()) for key in helpers})


def submission(stream):
    """Independently walk command boundaries for the 4 KiB XBUS ring."""
    if not stream or len(stream) % 8 or len(stream) >= 1 << 24:
        raise ValueError('invalid DP length')
    start = end = sync = 0
    chunks = []
    while end < len(stream):
        op = stream[end] & 63
        size = (32, 48, 96, 112, 96, 112, 160, 176)[op - 8] if 8 <= op <= 15 else (
            16 if op in (0x24, 0x25) else 8)
        if end + size > len(stream):
            raise ValueError('truncated DP command')
        if end + size - start > 4096:
            chunks.append([end, end, sync])
            start = end
        sync += int(op == 0x29)
        end += size
    if len(stream) >= 4096:
        chunks.append([end, end, sync])
    if sync != 1:
        raise ValueError('expected exactly one SyncFull')
    return dict(current=end, end=end, sync_count=sync, chunks=chunks)


def check_report(stream, stdout):
    receipt = submission(stream)
    lines = [f'CHUNK {c} {e} {s}'.encode() for c, e, s in receipt['chunks']]
    lines += [f'DP {len(stream)} {len(stream)} 1'.encode(), b'RDP_REFERENCE_REPLAY_OK']
    if stdout.splitlines() != lines:
        raise ValueError('missing or incomplete DP report')
    return receipt


def submit(runner, stream, initial, reject=None, receipt=None):
    with tempfile.TemporaryDirectory(prefix='hidden-') as tmp:
        base = Path(tmp)
        cmd, out = base / 'cmd', base / 'out'
        cmd.write_bytes(stream)
        args = [runner, cmd, out, '--report']
        for kind in KINDS:
            path = base / kind
            if kind != 'hidden' or reject != 'absent':
                path.write_bytes(initial[kind])
            args.extend(['--init-' + kind, path])
        if reject == 'duplicate':
            args.extend(args[-2:])
        if reject == 'missing_path':
            args.pop()
        paths = dict(rdram=out, tmem=base / 'out.tmem', hidden=base / 'out.hidden')
        result = subprocess.run(args, timeout=120 if len(stream) >= 4096 else 15,
                                capture_output=True, check=True)
        if reject:
            if (result.stdout.splitlines() != [b'RDP_REFERENCE_REPLAY_ERROR'] or
                    any(p.exists() for p in paths.values())):
                raise ValueError('invalid hidden input accepted')
            return
        verified = check_report(stream, result.stdout)
        if receipt is not None:
            receipt.update(verified)
        return {key: p.read_bytes() for key, p in paths.items()}


def compare(expected, actual):
    result = {}
    for kind in KINDS:
        a, b = expected[kind], actual[kind]
        if len(a) != oracle.SIZES[kind] or len(a) != len(b):
            raise ValueError('wrong output length')
        if kind == 'hidden' and b.translate(None, bytes(range(4))):
            raise ValueError('invalid hidden output bits')
        diff = seeded.byte_differences(a, b)
        if kind == 'hidden':
            diff['different_bits'] = (int.from_bytes(a, 'big') ^ int.from_bytes(b, 'big')).bit_count()
        result[kind] = dict(expected_sha256=digest(a), actual_sha256=digest(b), **diff)
    return dict(memory=result, status='different' if any(r['different_bytes'] for r in result.values()) else 'exact')


def controls(runner):
    initial = dict(rdram=bytes(range(256)) * 16384, tmem=bytes(reversed(range(256))) * 16,
                   hidden=bytes([3, 0, 2, 1]) * (1 << 19))
    sync = compare(initial, submit(runner, seeded.SYNC, initial))
    if sync['status'] != 'exact':
        raise ValueError('hidden sync identity failed')
    seed = initial['hidden']
    flipped = seed[:-1] + bytes([seed[-1] ^ 1])
    altered = dict(initial, hidden=flipped)
    actual = submit(runner, seeded.SYNC, altered)
    fault = compare(initial, actual)
    if (actual != altered or fault['status'] != 'different' or
            fault['memory']['hidden']['different_bits'] != 1 or
            fault['memory']['hidden']['first_byte'] != len(seed) - 1):
        raise ValueError('hidden one-bit control failed')
    bad = dict(short=seed[:-1], long=seed + b'\0', high=seed[:-1] + b'\4',
               duplicate=seed, absent=seed, missing_path=seed)
    for reason, data in bad.items():
        submit(runner, seeded.SYNC, dict(initial, hidden=data), reject=reason)
    return dict(status='exact', sync=sync, fault=fault, rejected=list(bad))


def family(suite):
    key, = (f for f in FAMILIES if suite == f or suite.startswith(f + '-'))
    return key


def case_row(name):
    suite = name.rsplit('-', 1)[0]
    return dict(case=name, suite=suite, family=family(suite))


def measure(runner, folder, name, hashes):
    suite = name.rsplit('-', 1)[0]
    row = case_row(name)
    try:
        data = oracle.read_case(folder, name, hashes)
    except (OSError, ValueError):
        return dict(**row, status='blocked_oracle')
    stream = data['dpc'] + (seeded.SYNC if suite.startswith('texture-load-') else b'')
    initial = {k: data['init_' + k] for k in KINDS}
    initial['tmem'] = seeded.logical_tmem(initial['tmem'])
    data['tmem'] = seeded.logical_tmem(data['tmem'])
    row.update(stream_sha256=digest(stream), stream_bytes=len(stream),
               initial={k: digest(v) for k, v in initial.items()})
    try:
        receipt = {}
        actual = submit(runner, stream, initial, receipt=receipt)
        row['submission'] = receipt
        row.update(compare(data, actual))
    except subprocess.TimeoutExpired:
        row.update(status='timeout')
    except (OSError, ValueError, subprocess.CalledProcessError):
        row.update(status='invalid_submission')
    return row


def counts(rows):
    return dict(cases=len(rows), status=Counter(row['status'] for row in rows),
                hidden_different_bits=sum(row['memory']['hidden']['different_bits'] for row in rows
                                          if 'memory' in row))


def totals(rows, checks):
    names = oracle.inventory()['cases']
    if [r['case'] for r in rows] != names or any(
            r['suite'] != r['case'].rsplit('-', 1)[0] or r['family'] != family(r['suite']) for r in rows):
        raise ValueError('incomplete or relabeled RDP inventory')
    panel = [row for row in rows if row['case'] in sampling.NAMES]
    groups = {key: counts([r for r in panel if sampling.NAMES[r['case']] == key])
              for key in sorted(set(sampling.NAMES.values()))}
    families = {key: counts([r for r in rows if r['family'] == key]) for key in FAMILIES}
    passed = checks['status'] == 'exact' and all(row['status'] == 'exact' for row in rows)
    return dict(**counts(rows), gate='passed' if passed else 'open',
                expanded=dict(**counts(panel), families=groups), families=families)


def replay(runner, folder, root, core_sha, runner_sha):
    before = identity(root, runner, core_sha, runner_sha)
    manifest = oracle.load_manifest()
    try:
        checks = controls(runner)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        # Only locally generated control errors are safe to include verbatim.
        cause = str(exc) if type(exc) is ValueError else type(exc).__name__
        checks = dict(status='failed', cause=cause)
        rows = [dict(case_row(n), status='blocked_control') for n in manifest['inputs']]
        receipt_sha = None
    else:
        receipt_sha, _ = oracle.receipt(folder)
        rows = [measure(runner, folder, n, hashes) for n, hashes in manifest['inputs'].items()]
        if receipt_sha != oracle.receipt(folder)[0]:
            raise ValueError('generator receipt changed during replay')
    verify_seeded.compare(before, identity(root, runner, core_sha, runner_sha))
    return dict(mode='default', identity=before, generator_receipt_sha256=receipt_sha,
                controls=checks, totals=totals(rows, checks), rows=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runner', type=Path)
    parser.add_argument('folder', type=Path)
    parser.add_argument('report', type=Path)
    parser.add_argument('--source-root', type=Path, default=verify_seeded.ROOT)
    parser.add_argument('--core-sha256', required=True)
    parser.add_argument('--runner-sha256', required=True)
    parser.add_argument('--check', type=Path)
    args = parser.parse_args()
    if args.check:
        expected = json.loads(args.check.read_bytes(), object_pairs_hook=unique_keys)
    result = replay(args.runner.resolve(), args.folder, args.source_root, args.core_sha256, args.runner_sha256)
    if args.check:
        verify_seeded.compare(expected, result)
    with args.report.open('x') as out:
        print(json.dumps(result, indent=2), file=out)
    print(json.dumps(result['totals']))
    if result['totals']['gate'] != 'passed':
        raise SystemExit('RDP gate open')


if __name__ == '__main__':
    main()
