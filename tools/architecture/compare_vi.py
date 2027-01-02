"""Replay the frozen VI panel in software and join receipts to the prepared inputs."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from inventory import HERE, vi, video


def summarize(folder, suite, digest):
    observed = vi.verify(folder, digest)
    rows = observed['fields']
    if observed['suite'] != suite['name'] or len(rows) != suite['fields']:
        raise ValueError('wrong suite or truncated prefix')
    for key, sha in suite['field_zero'].items():
        if observed['files']['0.' + key] != sha:
            raise ValueError('field zero drift')
    return dict(name=suite['name'], native=suite['native'], reference=observed['reference'],
                receipt_sha256=digest, fields=len(rows),
                executable=observed['artifacts']['vi-conformance'],
                nonempty=sum(bool(r['pixels']) for r in rows),
                dual_raw=sum(r.get('dual_nonempty_raw_equal', False) for r in rows),
                rgba_equal=sum(r['rgba_equal'] for r in rows),
                alpha_differences=sum(r['alpha_differences'] for r in rows))


def run(args):
    doc = json.loads((HERE / 'video.json').read_text(), object_pairs_hook=vi.unique_keys)
    if doc != video():
        raise ValueError('video input drift')
    args.out.mkdir(mode=0o700)
    failed = False
    for suite in doc['vi']:
        name = suite['name']
        folder = args.out / name
        command = [sys.executable, '-B', str(vi.HERE / 'vi_capture.py'), '--source', args.source,
                   '--build', args.build, '--lavapipe', args.lavapipe, '--out', folder,
                   '--suite', name, '--fields', str(suite['fields'])]
        with (args.out / (name + '.out')).open('w') as stdout, (args.out / (name + '.err')).open('w') as stderr:
            result = subprocess.run(command, stdout=stdout, stderr=stderr)
        if result.returncode:
            failed = True
            report = dict(name=name, status='capture failed', exit_code=result.returncode)
        else:
            report = summarize(folder, suite, vi.fingerprint(folder / 'receipt.json'))
        with (args.out / 'panel.jsonl').open('a') as log:
            print(json.dumps(report, sort_keys=True), file=log)
        print(name, result.returncode, flush=True)
    return int(failed)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('source', 'build', 'lavapipe', 'out'):
        parser.add_argument('--' + option, required=True, type=Path)
    sys.exit(run(parser.parse_args()))
