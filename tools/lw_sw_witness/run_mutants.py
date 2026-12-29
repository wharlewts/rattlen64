#!/usr/bin/env python3
"""Run the witness on each hand-written bug.

A failed proof does not show that a theorem is false. This does: the witness checks the
preconditions of each theorem on a concrete state and then compares the result.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def one(m):
    with tempfile.TemporaryDirectory(prefix='witness-') as t:
        t = Path(t)
        skip = shutil.ignore_patterns('target')
        shutil.copytree(ROOT / 'crates', t / 'crates', ignore=skip)
        shutil.copytree(HERE, t / 'tools' / HERE.name, ignore=skip)
        if m['before']:
            p = t / 'crates' / m['file']
            lines = p.read_text().splitlines(True)
            # The line may have moved in a later tree. The text must still be unique near it.
            hits = [i for i, x in enumerate(lines) if x == m['before']]
            if not hits:
                return dict(id=m['id'], verdict='source changed')
            at = min(hits, key=lambda i: abs(i - m['line'] + 1))
            lines[at] = m['after']
            p.write_text(''.join(lines))
        r = subprocess.run(['cargo-rattle', 'run'], cwd=t / 'tools' / HERE.name,
                           capture_output=True, text=True, timeout=300)
    rows = [x for x in r.stdout.splitlines() if 'preconditions' in x]
    wrong = [x for x in rows if 'preconditions true result false' in x]
    if len(rows) != 16:
        # A crash after the build is also a wrong result, but it is reported by its own name.
        return dict(id=m['id'], verdict='no result', exit=r.returncode, tail=(r.stdout + r.stderr)[-300:])
    return dict(id=m['id'], verdict='violates' if wrong else 'not shown', cases=wrong)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mutants', type=Path, nargs='+')
    ap.add_argument('--workers', type=int, default=4)
    a = ap.parse_args()
    ms = [dict(id='unmodified', before='')]
    for f in a.mutants:
        ms += json.loads(f.read_text())['mutants']
    with ThreadPoolExecutor(a.workers) as pool:
        for row in pool.map(one, ms):
            print(json.dumps(row), flush=True)
