"""Survey visible RDRAM and TMEM on the archived runner without hidden I/O.

Diagnostic only. No observation here can satisfy the coverage gate.
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import tempfile

from draws import digest, unique_keys
import hidden_oracle as oracle
import seeded
import verify_seeded

BASE = verify_seeded.ROOT / 'docs/validation/expanded-sampling.json'
BASE_SHA = '9f0bb02bbe5d78dde0cfca00b5a3daadd0cb583dea20a1f68d8db9791adf7403'


def identity(runner):
    raw = BASE.read_bytes()
    if digest(raw) != BASE_SHA:
        raise ValueError('unexpected baseline receipt')
    prior = json.loads(raw, object_pairs_hook=unique_keys)['identity']
    actual = verify_seeded.identity(runner)
    verify_seeded.compare({key: prior[key] for key in actual}, actual)
    return dict(**actual, inventory_sha256=oracle.INVENTORY_SHA, manifest_sha256=oracle.MANIFEST_SHA,
                diagnostic_sha256=digest(Path(__file__).read_bytes()), receipt_sha256=BASE_SHA)


def memory_delta(expected, actual):
    return dict(expected_sha256=digest(expected), actual_sha256=digest(actual),
                **seeded.byte_differences(expected, actual))


def submit(runner, stream, data):
    if len(stream) >= 4096:
        return dict(visible='unsupported_xbus_length')
    with tempfile.TemporaryDirectory(prefix='visible-') as tmp:
        cmd, ram, tex, out = [Path(tmp) / x for x in ('cmd', 'ram', 'tex', 'out')]
        cmd.write_bytes(stream)
        ram.write_bytes(data['init_rdram'])
        tex.write_bytes(seeded.logical_tmem(data['init_tmem']))
        args = [runner, cmd, out, '--report', '--init-rdram', ram, '--init-tmem', tex]
        result = subprocess.run(args, timeout=15, capture_output=True, check=True)
        report = f'DP {len(stream)} {len(stream)} 1'.encode()
        if result.stdout.splitlines() != [report, b'RDP_REFERENCE_REPLAY_OK']:
            return dict(visible='invalid_submission')
        rdram = memory_delta(data['rdram'], out.read_bytes())
        tmem = memory_delta(seeded.logical_tmem(data['tmem']), (out.parent / 'out.tmem').read_bytes())
        exact = not rdram['different_bytes'] and not tmem['different_bytes']
        return dict(visible='exact' if exact else 'different', rdram=rdram, tmem=tmem)


def measure(runner, folder, name, hashes):
    suite = name.rsplit('-', 1)[0]
    row = dict(case=name, suite=suite, hidden='unsupported')
    try:
        data = oracle.read_case(folder, name, hashes)
    except (OSError, ValueError):
        return dict(**row, visible='blocked_oracle')
    stream = data['dpc'] + (seeded.SYNC if suite.startswith('texture-load-') else b'')
    row.update(stream_sha256=digest(stream), stream_bytes=len(stream),
               expected_hidden_sha256=hashes['hidden'], init_hidden_sha256=hashes['init_hidden'])
    try:
        row.update(submit(runner, stream, data))
    except subprocess.TimeoutExpired:
        row.update(visible='timeout')
    except (OSError, ValueError, subprocess.CalledProcessError):
        row.update(visible='invalid_submission')
    return row


def totals(rows):
    frozen = oracle.inventory()
    if [r['case'] for r in rows] != frozen['cases'] or any(
            r['suite'] != r['case'].rsplit('-', 1)[0] or r['hidden'] != 'unsupported' for r in rows):
        raise ValueError('incomplete or mislabeled baseline')
    def count(group):
        return dict(visible=Counter(r['visible'] for r in group), hidden=Counter(r['hidden'] for r in group))
    suites = {suite: count([r for r in rows if r['suite'] == suite]) for suite in frozen['rdp']}
    return dict(**count(rows), coverage_gate='open', suites=suites)


def replay(runner, folder):
    before = identity(runner)
    manifest = oracle.load_manifest()
    rows = [measure(runner, folder, n, hashes) for n, hashes in manifest['inputs'].items()]
    verify_seeded.compare(before, identity(runner))
    return dict(mode='default', identity=before, totals=totals(rows), rows=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runner', type=Path)
    parser.add_argument('folder', type=Path)
    parser.add_argument('report', type=Path)
    args = parser.parse_args()
    result = replay(args.runner.resolve(), args.folder)
    with args.report.open('x') as out:
        print(json.dumps(result, indent=2), file=out)
    print(json.dumps({k: v for k, v in result['totals'].items() if k != 'suites'}))
    if set(result['totals']['visible']) - {'exact', 'different', 'unsupported_xbus_length'}:
        raise SystemExit('incomplete baseline diagnostics')


if __name__ == '__main__':
    main()
