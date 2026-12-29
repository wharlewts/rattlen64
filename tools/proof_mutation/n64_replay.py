"""Replay the historical n64 mutations with concrete behavioral witnesses."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import mutate

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1] / 'crates'
EXPECTED = {
    'n64-E1': 7, 'n64-E2': 42, 'n64-E3': 0, 'n64-E4': 1, 'n64-E5': 30,
    'n64-N1': 1, 'n64-N2': 4660, 'n64-N3': 5, 'n64-N4': 0, 'n64-N5': 2,
}


def relocate(root=ROOT):
    old = json.loads((HERE / 'fetch-rerun-mutants.json').read_text())
    current = [row for _, row in mutate.candidates(root, 'n64')]
    for row in old['mutants']:
        if row['crate'] != 'n64':
            continue
        keys = ('file', 'function', 'before', 'after')
        matches = [c for c in current if all(row[k] == c[k] for k in keys)]
        if len(matches) != 1:
            raise ValueError(f"{row['id']}: {len(matches)} candidate sites")
        yield dict(id=row['id'], **matches[0])


def observe(row, witness="n64_witness.rt", expected=EXPECTED):
    with tempfile.TemporaryDirectory(prefix='n64-witness-') as name:
        tmp = Path(name)
        shutil.copytree(ROOT, tmp / 'crates', ignore=shutil.ignore_patterns('target'))
        if row:
            path = tmp / 'crates' / row['file']
            lines = path.read_text().splitlines(True)
            at = row['line'] - 1
            if lines[at] != row['before']:
                raise ValueError('source moved during replay')
            lines[at] = row['after']
            path.write_text(''.join(lines))

        # Reuse the existing top-level witness dependency graph in an isolated package.
        package = tmp / 'tools/n64_witness'
        (package / 'src').mkdir(parents=True)
        manifest = (HERE.parent / 'lw_sw_witness/Rattle.json').read_text()
        (package / 'Rattle.json').write_text(manifest.replace('lw_sw_witness', 'n64_witness'))
        shutil.copyfile(HERE / witness, package / 'src/main.rt')
        env = dict(os.environ, ANTT_CACHE_DIR=str(tmp / 'cache'))
        env.pop('CARGO_TARGET_DIR', None)
        output = subprocess.check_output(['cargo-rattle', 'run', '-q'], cwd=package,
                                         env=env, text=True, timeout=300)
    pairs = [line.split() for line in output.splitlines() if line.startswith(('n64-', 'bus-', 'vi_ai-'))]
    values = {key: int(v) for key, v in pairs}
    if len(pairs) != len(expected) or values.keys() != expected.keys():
        raise ValueError(f'incomplete observations: {output}')
    return values


def witnesses(rows, workers):
    base = observe(None)
    if base != EXPECTED:
        raise ValueError(f'unexpected original observations: {base}')
    results = {}
    with ThreadPoolExecutor(workers) as pool:
        for row, values in zip(rows, pool.map(observe, rows)):
            changes = {key: v for key, v in values.items() if v != base[key]}
            key = row['id']
            if set(changes) != {key}:
                raise ValueError(f'{key} has unexpected differences: {changes}')
            results[key] = dict(line=row['line'], function=row['function'],
                                original=base[key], mutated=changes[key])
    return results


def prove(plan, workers):
    # Avoid reusing any completed IDs or proof artifacts from a past source tree.
    with tempfile.TemporaryDirectory(prefix='n64-proof-') as name:
        tmp = Path(name)
        path = tmp / 'plan.json'
        out = tmp / 'results.jsonl'
        path.write_text(json.dumps(plan))
        mutate.run(argparse.Namespace(mutants=path, crates=ROOT, out=out, scratch=tmp,
                                      workers=workers, timeout=900))
        rows = [json.loads(line) for line in out.read_text().splitlines()]
    return classify(rows)


def classify(rows):
    results = {}
    for row in rows:
        key = row['id']
        verdict = mutate.verdict(row['own'])
        if key in results or verdict not in ('killed', 'survived') or verdict != row['verdict']:
            raise ValueError(row)
        if verdict == 'survived' and row['own']['errors']:
            raise ValueError(row)
        if key.startswith('base-') and verdict != 'survived':
            raise ValueError(row)
        results[key] = dict(verdict=verdict, rc=row['own']['rc'], goals=row['own']['goals'],
                            errors=row['own']['errors'])
    if results.keys() != EXPECTED.keys() | {'base-n64', 'base-history'}:
        raise ValueError('incomplete proof run')
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers', type=int, default=2)
    parser.add_argument('--prove', action='store_true', help='also run mutation proofs')
    args = parser.parse_args()
    rows = list(relocate())
    if sorted(r['id'] for r in rows) != sorted(EXPECTED):
        raise ValueError('unexpected historical sample')
    tree = mutate.digest(ROOT)
    report = dict(crates_sha256=tree, witnesses=witnesses(rows, args.workers))
    if args.prove:
        report['proofs'] = prove(dict(crates_sha256=tree, mutants=rows), args.workers)
    if mutate.digest(ROOT) != tree:
        raise ValueError('sources changed during replay')
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
