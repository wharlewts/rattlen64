#!/usr/bin/env python3
"""Seeded random mutation score for the console proofs.

gen   choose mutants from function bodies only. Contracts are never edited.
run   prove each mutant in its own crate, then prove n64 if that crate accepts it.
score classify results per crate, separating invalid and reviewed-equivalent mutants.

Only builder-style environments with cargo-rattle can use run.
"""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'verify_cleanroom'))
from audit_proofs import CRATES, scan_functions, strip_rust_comments_and_strings  # noqa: E402

OPERATORS = [
    (r'wrapping_add\(', 'wrapping_sub('), (r'wrapping_sub\(', 'wrapping_add('),
    (r' == ', ' != '), (r' != ', ' == '), (r' \| ', ' & '), (r' \^ ', ' | '),
    (r' < ', ' >= '), (r' && ', ' || '), (r' \|\| ', ' && '),
    (r'\btrue\b', 'false'), (r'\bfalse\b', 'true'), (r'if !', 'if '),
    (r'\|= ', '&= '), (r' >> 16', ' >> 8'), (r' << 8', ' << 4'),
]
SKIP = re.compile(r'\bfn\b|\bensures\b|\brequires\b|\binvariant\b|\bdecreases\b|≡|→|×')


def digest(root, edit=None):
    h = hashlib.sha256()
    for p in sorted(p for p in root.rglob('*') if p.is_file() and 'target' not in p.parts):
        path = str(p.relative_to(root))
        data = p.read_bytes()
        if edit and path == edit['file']:
            lines = data.decode().splitlines(True)
            index = edit['line'] - 1
            if index < 0 or lines[index] != edit['before']:
                raise ValueError('wrong mutation source line')
            lines[index] = edit['after']
            data = ''.join(lines).encode()
        h.update(path.encode() + b'\0' + data + b'\0')
    return h.hexdigest()


def candidates(root, crate):
    """Yield (annotated, record) for every operator match in a function body."""
    for path in sorted((root / crate / 'src').rglob('*.rt')):
        raw = path.read_text()
        clean = strip_rust_comments_and_strings(raw)
        lines, cl = raw.splitlines(True), clean.splitlines(True)
        for fn in scan_functions(clean):
            first = fn['end_line'] - fn['body_lines']
            annotated = 'ensures' in ''.join(cl[fn['start_line'] - 1:first + 1])
            for i in range(first, fn['end_line']):
                code = lines[i].split('//')[0]
                if SKIP.search(code):
                    continue
                for pattern, new in OPERATORS:
                    m = re.search(pattern, code)
                    if m:
                        yield annotated, dict(
                            crate=crate, file=str(path.relative_to(root)), line=i + 1,
                            function=fn['name'], annotated=annotated, before=lines[i],
                            after=lines[i][:m.start()] + new + lines[i][m.end():])


def gen(args):
    rows = []
    for crate in CRATES:
        pools = {True: [], False: []}
        for annotated, row in candidates(args.crates, crate):
            pools[annotated].append(row)
        for annotated, pool in pools.items():
            # Independent stream per stratum, so adding a crate cannot reshuffle others.
            random.Random(f'{args.seed}/{crate}/{annotated}').shuffle(pool)
            seen = set()
            for row in pool:
                key = row['file'], row['function']
                if key in seen or len(seen) == args.count:
                    continue
                seen.add(key)
                rows.append(dict(id=f"{crate}-{'E' if annotated else 'N'}{len(seen)}", **row))
    args.out.write_text(json.dumps(dict(seed=args.seed, count=args.count,
                                        crates_sha256=digest(args.crates), mutants=rows), indent=1) + '\n')
    print(len(rows), 'mutants')


def diagnostic_lines(text):
    """Keep the terminal verdict even when many clauses fail before it."""
    lines = [x[:400] for x in text.splitlines() if x.startswith('error')]
    return lines if len(lines) <= 12 else lines[:11] + lines[-1:]


def prove(crates, crate, work, timeout):
    env = dict(os.environ, ANTT_CACHE_DIR=str(work / ('cache-' + crate)))
    env.pop('CARGO_TARGET_DIR', None)
    start = time.time()
    try:
        r = subprocess.run(['cargo-rattle', 'prove', '--no-cache'], cwd=crates / crate, env=env,
                           capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return dict(rc=None, seconds=timeout, errors=['timeout'])
    text = r.stdout + '\n' + r.stderr
    return dict(rc=r.returncode, seconds=round(time.time() - start, 1),
                errors=diagnostic_lines(text),
                goals=sorted(set(re.findall(r'[\w-]+-(?:returns[\w-]*|allowed)\b', text)))[:20])


def verdict(result):
    if result['rc'] == 0:
        return 'survived'
    if result['rc'] is None:
        return 'timeout'
    errors = '\n'.join(result['errors'])
    # Only a failed theorem is a kill. Type errors and tool failures are not.
    if 'the theorem of `' in errors and 'nothing is proved' in errors:
        return 'killed'
    return 'invalid'


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError('duplicate identity or result field')
    return fields


def binding(plan, plan_sha256, key):
    if not plan_sha256:
        raise ValueError('missing plan digest')
    source = plan['crates_sha256']
    target = source if key in ('base-n64', 'base-history') else plan['worker_sha256'][key]
    return dict(id=key, crates_sha256=source, plan_sha256=plan_sha256, worker_sha256=target)


def checked_results(plan, lines, partial=False, *, plan_sha256=None):
    """Check worker coverage and verdicts before resuming or scoring a sample."""
    crates = {'base-n64': 'n64', 'base-history': 'history'}
    for item in plan['mutants']:
        key = item['id']
        if key in crates:
            raise ValueError(f'duplicate mutation ID {key}')
        crates[key] = item['crate']
    rows = {}
    for line in lines:
        row = json.loads(line, object_pairs_hook=unique_fields if 'worker_sha256' in plan else None)
        key = row['id']
        if key in rows or key not in crates:
            raise ValueError(f'duplicate or unexpected result {key}')
        if 'worker_sha256' in plan and row.get('binding') != binding(plan, plan_sha256, key):
            raise ValueError(f'wrong mutation execution identity for {key}')
        own = verdict(row['own'])
        dependent = own == 'survived' and crates[key] not in ('n64', 'history')
        if dependent != ('n64' in row):
            raise ValueError(f'incorrect dependent proof coverage for {key}')
        outcome = verdict(row['n64']) if dependent else own
        if row['verdict'] != outcome:
            raise ValueError(f'inconsistent verdict for {key}')
        rows[key] = row
    if not partial and rows.keys() != crates.keys():
        raise ValueError(f'missing results {sorted(crates.keys() - rows.keys())}')
    return rows


def run(args):
    raw_plan = args.mutants.read_bytes()
    plan_sha256 = hashlib.sha256(raw_plan).hexdigest()
    plan = json.loads(raw_plan)
    if 'worker_sha256' in plan:
        plan = json.loads(raw_plan, object_pairs_hook=unique_fields)
    if digest(args.crates) != plan['crates_sha256']:
        raise SystemExit('crates differ from the tree used by gen')
    lines = args.out.read_text().splitlines() if args.out.exists() else []
    if 'worker_sha256' in plan:
        expected = {m['id']: digest(args.crates, m) for m in plan['mutants']}
        if expected != plan['worker_sha256'] or plan['crates_sha256'] in expected.values():
            raise ValueError('wrong worker source digests')
    done = checked_results(plan, lines, partial=True, plan_sha256=plan_sha256)

    def one(m):
        work = Path(tempfile.mkdtemp(prefix='mut-', dir=args.scratch))
        try:
            shutil.copytree(args.crates, work / 'crates', ignore=shutil.ignore_patterns('target'))
            if 'worker_sha256' in plan:
                source = digest(work / 'crates')
                if source != plan['crates_sha256']:
                    raise ValueError('copied mutation source differs')
            if 'file' in m:
                p = work / 'crates' / m['file']
                lines = p.read_text().splitlines(True)
                if lines[m['line'] - 1] != m['before']:
                    raise RuntimeError('source line moved')
                lines[m['line'] - 1] = m['after']
                p.write_text(''.join(lines))
            if 'worker_sha256' in plan:
                identity = dict(id=m['id'], crates_sha256=source, plan_sha256=plan_sha256,
                                worker_sha256=digest(work / 'crates'))
                if identity != binding(plan, plan_sha256, m['id']):
                    raise ValueError('edited mutation source differs')
            own = prove(work / 'crates', m['crate'], work, args.timeout)
            row = dict(id=m['id'], own=own, verdict=verdict(own))
            # n64 depends on every other console crate except history.
            if row['verdict'] == 'survived' and m['crate'] not in ('n64', 'history'):
                row['n64'] = prove(work / 'crates', 'n64', work, args.timeout)
                row['verdict'] = verdict(row['n64'])
            if 'worker_sha256' in plan:
                row['binding'] = identity
        finally:
            shutil.rmtree(work, ignore_errors=True)
        with args.out.open('a') as f:
            f.write(json.dumps(row) + '\n')

    base = [dict(id='base-' + c, crate=c) for c in ('n64', 'history')]
    todo = [m for m in base + plan['mutants'] if m['id'] not in done]
    with ThreadPoolExecutor(args.workers) as pool:
        list(pool.map(one, todo))


def score(args):
    raw_plan = args.mutants.read_bytes()
    plan_sha256 = hashlib.sha256(raw_plan).hexdigest()
    plan = json.loads(raw_plan)
    if 'worker_sha256' in plan:
        plan = json.loads(raw_plan, object_pairs_hook=unique_fields)
    rows = checked_results(plan, args.results.read_text().splitlines(), plan_sha256=plan_sha256)
    equivalent = json.loads(args.equivalent.read_text()) if args.equivalent else {}
    for base in ('base-n64', 'base-history'):
        if rows[base]['verdict'] != 'survived':
            raise SystemExit(base + ' does not prove, so no score is meaningful')
    table, survivors = defaultdict(lambda: defaultdict(int)), []
    for m in plan['mutants']:
        v = rows[m['id']]['verdict']
        if m['id'] in equivalent:
            if v != 'survived':
                raise SystemExit(m['id'] + ' is listed as equivalent but was ' + v)
            v = 'equivalent'
        for key in (m['crate'], 'total'):
            table[key][v] += 1
            table[key][v + ('/E' if m['annotated'] else '/N')] += 1
        if v == 'survived':
            survivors.append(m)
    cols = ('killed', 'survived', 'equivalent', 'invalid', 'timeout')
    print('| Crate | Killed | Survived | Equivalent | Invalid | Timeout | Score | With contract | Without |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for crate in [*CRATES, 'total']:
        t = table[crate]

        def rate(suffix):
            k, s = t['killed' + suffix], t['survived' + suffix]
            return f'{k}/{k + s}' if k + s else 'n/a'
        print(f'| {crate} | ' + ' | '.join(str(t[c]) for c in cols)
              + f" | {rate('')} | {rate('/E')} | {rate('/N')} |")
    print('\n| Survivor | Location | Function | Contract | Change |\n|---|---|---|---|---|')
    for m in survivors:
        a, b = (x.strip().replace('|', '\\|') for x in (m['before'], m['after']))
        print(f"| {m['id']} | {m['file']}:{m['line']} | {m['function']} | "
              f"{'yes' if m['annotated'] else 'no'} | `{a}` → `{b}` |")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    p = sub.add_parser('gen')
    p.add_argument('--crates', type=Path, required=True)
    p.add_argument('--seed', type=int, default=20261228)
    p.add_argument('--count', type=int, default=5, help='mutants per crate and stratum')
    p.add_argument('--out', type=Path, required=True)
    p.set_defaults(func=gen)
    p = sub.add_parser('run')
    p.add_argument('--crates', type=Path, required=True)
    p.add_argument('--mutants', type=Path, required=True)
    p.add_argument('--scratch', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True, help='JSONL. Finished ids are skipped on restart')
    p.add_argument('--workers', type=int, default=8)
    p.add_argument('--timeout', type=int, default=900)
    p.set_defaults(func=run)
    p = sub.add_parser('score')
    p.add_argument('--mutants', type=Path, required=True)
    p.add_argument('--results', type=Path, required=True)
    p.add_argument('--equivalent', type=Path, help='JSON object: id to reviewed reason')
    p.set_defaults(func=score)
    args = ap.parse_args()
    args.func(args)


if __name__ == '__main__':
    main()
