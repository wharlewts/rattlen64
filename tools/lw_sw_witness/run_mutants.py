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
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


sys.path.insert(0, str(ROOT / "tools/verify_cleanroom"))
from audit_proofs import scan_functions, strip_rust_comments_and_strings


def locate(source, m):
    """Identify the exact instruction even after contracts move the body."""
    functions = [f for f in scan_functions(strip_rust_comments_and_strings(source))
                 if f["name"] == m["function"]]
    if len(functions) != 1:
        raise ValueError(f"{m['id']}: function absent or ambiguous")
    fn = functions[0]
    lines = source.splitlines(True)
    start, end = fn["end_line"] - fn["body_lines"], fn["end_line"]
    if m["function"] == "exec_aligned_load":
        # LL and LW share several source lines. Only target the LW arm.
        arms = [i for i in range(start, end) if lines[i].strip() == "0x23 => {"]
        if len(arms) != 1:
            raise ValueError(f"{m['id']}: expected one LW arm")
        start = arms[0] + 1
        end = next((i for i in range(start, end) if lines[i].strip() == "}"), None)
        if end is None:
            raise ValueError("unterminated LW arm")
    hits = [i for i in range(start, end) if lines[i] == m["before"]]
    if len(hits) != 1:
        raise ValueError(f"{m['id']}: expected one matching statement")
    return hits[0]


def one(m):
    with tempfile.TemporaryDirectory(prefix='witness-') as t:
        t = Path(t)
        skip = shutil.ignore_patterns('target')
        shutil.copytree(ROOT / 'crates', t / 'crates', ignore=skip)
        shutil.copytree(HERE, t / 'tools' / HERE.name, ignore=skip)
        if m['before']:
            p = t / 'crates' / m['file']
            lines = p.read_text().splitlines(True)
            at = locate(''.join(lines), m)
            lines[at] = m['after']
            p.write_text(''.join(lines))
        r = subprocess.run(['cargo-rattle', 'run'], cwd=t / 'tools' / HERE.name,
                           capture_output=True, text=True, timeout=300)
    rows = [x for x in r.stdout.splitlines() if 'preconditions' in x]
    wrong = [x for x in rows if 'preconditions true result false' in x]
    if (r.returncode != 0 or len(set(rows)) != 16 or len(rows) != 16
            or any(not row.endswith(("preconditions true result true",
                                     "preconditions true result false")) for row in rows)):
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
        failed = False
        for row in pool.map(one, ms):
            print(json.dumps(row), flush=True)
            expected = 'not shown' if row['id'] == 'unmodified' else 'violates'
            failed |= row['verdict'] != expected
    raise SystemExit(int(failed))
