"""Compare timer runners under the same emulator-only nonce for each clock ROM."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import secrets
import subprocess
import tempfile

from differential_replay import digest
import restore
import restore_fill
import timer_prefix


def images(root, fills):
    for name, row in restore.inventory().items():
        if name in restore.VARIABLE:
            yield root/name, row
    if fills is not None:
        for name, row in restore_fill.inventory().items():
            if row['unit'] == 'DPC':
                yield fills/name, row


def run(runner, data, nonce, pipeline):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/'boot.z64'
        with path.open('xb') as stream:
            stream.write(data)
            stream.seek(0x03f00fc0)
            stream.write(nonce)
        argv = [runner, path, str(timer_prefix.LIMIT)]
        return subprocess.check_output(argv + (['--pipeline'] if pipeline else []), timeout=120)


def compare(path, expected, reference, candidate, warm, pipeline):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f'{path} image hash mismatch')
    nonce = secrets.token_bytes(8)
    logs = [run(runner, data, nonce, pipeline) for runner in (reference, candidate)]
    rows = [timer_prefix.parse(log, nonce, pipeline, path.stem.endswith('-silent'), warm=warm)
            for log in logs]
    if logs[0] != logs[1]:
        keys = [key for key, a, b in zip(timer_prefix.KEYS, *rows) if a != b]
        raise ValueError(f'{path} runner output differs, changed records {keys}')
    return dict(layout=path.parent.name, profile=path.stem, rom_sha256=expected,
                warm=warm, pipeline=pipeline, nonce=nonce.hex(),
                stdout_sha256=sha256(logs[0]).hexdigest(), records_sha256=digest(rows[0]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('images', type=Path)
    parser.add_argument('--fills', type=Path)
    parser.add_argument('--jobs', type=int, default=1)
    parser.add_argument('--warm', action='store_true')
    parser.add_argument('--pipeline', action='store_true')
    args = parser.parse_args()
    ref, cand = args.reference.resolve(), args.candidate.resolve()
    hashes = [sha256(path.read_bytes()).hexdigest() for path in (ref, cand)]
    jobs = [(folder/(profile+'.z64'), row[key]) for folder, row in images(args.images, args.fills)
            for profile, key in zip(restore.PROFILES, ('rom_sha256', 'silent_sha256'))]

    def execute(job):
        return compare(*job, ref, cand, args.warm, args.pipeline)

    with ThreadPoolExecutor(args.jobs) as pool:
        for result in pool.map(execute, jobs):
            print(json.dumps(dict(result, reference=hashes[0], candidate=hashes[1])), flush=True)


if __name__ == '__main__':
    main()
