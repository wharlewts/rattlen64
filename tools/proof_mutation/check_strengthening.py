"""Validate the directed, spent-pool postcondition experiment in strengthening/."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

import mutate
import wave9_inventory as wave9
from audit_proofs import (CRATES, audit_static_hygiene, find_matching_brace, scan_functions,
                          strip_rust_comments_and_strings)
from replay_core import tree_digest

HERE = Path(__file__).resolve().parent
BUNDLE = HERE / 'strengthening'
CORES = {
    'before': '306be4642b5647d337148a570e97550b321fda499a0d029d019d7ff90cb25c7c',
    'after': '833bf7c94fa3ada82e6b4709760e4719e851f60ab13de9f2817e95b2a63ca4dc',
}
PLANS = {
    'helpers': 'e52cfe3e93b08ffa16d367591c48a9d96247356bcdc0df8902dd798db8c32004',
    'before': 'd75f60af84195fdca03321278cebaabef7d23a37438e1c838c75bca9a0901995',
    'after': '4082b6fa77063e5118cf79b683c4d9725541313737a44b2db45c6983960615e9',
}
STREAMS = {
    'helpers': '5b19b86a72bb1127f759d2c5c0d3d744c0cfe081a8344015d6ce5ac7b4fe0c58',
    'before': 'ef0c55e8f3b32f6571fffde9cd5f6f22f82fe3b8b78a1fcc19079ce01f16ce5e',
    'after': '7587cf840fb445a90286cbe05cc854558ced98a1b57fd6195d91a1a88700b58a',
}
PROOF_LOG = '4b63c13faa3662b410d7658157373caba006bf825a39667d7503479d11643dce'
EXECUTABLE = '291b1d249652f207e6d18b0a6ca3ddae2f3ad47f2bda29fc56692eb1a1f2c3ca'


def executable(text):
    """Retain the full source including requires, removing only ensures and ghost blocks."""
    clean = strip_rust_comments_and_strings(text)
    for match in reversed(list(re.finditer(r'\b(ghost|ensures)\s*\{', clean))):
        start = clean.rfind('\n', 0, match.start()) + 1
        if text[start:match.start()].strip():
            start = match.start()
        end = find_matching_brace(clean, match.end() - 1) + 1
        if match.group(1) == 'ghost':
            if text[end:end + 1] != ';':
                raise ValueError('unexpected ghost statement')
            end += 1
        if text[end:end + 1] == '\n':
            end += 1
        text = text[:start] + text[end:]
    return text


def executable_digest(root):
    h = sha256()
    for path in sorted(p for c in CRATES for p in (root / c / 'src').rglob('*.rt')):
        h.update(path.relative_to(root).as_posix().encode() + b'\0')
        h.update(executable(path.read_text()).encode() + b'\0')
    return h.hexdigest()


def context(root, item):
    """Bind each operator to its enclosing function and the two lines either side."""
    source = (root / item['file']).read_text()
    line = item['line']
    functions = scan_functions(strip_rust_comments_and_strings(source))
    if not any(f['name'] == item['function'] and f['end_line'] - f['body_lines'] < line <= f['end_line']
               for f in functions):
        raise ValueError(f"{item['id']}: moved outside function")
    lines = source.splitlines(keepends=True)
    if lines[line - 1] != item['before'] or item['before'] == item['after']:
        raise ValueError(f"{item['id']}: changed site")
    return lines[line - 3:line + 2]


def check_plan(plan, sites):
    if len(plan['mutants']) != len(sites) or {m['id'] for m in plan['mutants']} != sites.keys():
        raise ValueError('duplicate, missing or extra witness')
    for item in plan['mutants']:
        if item != dict(sites[item['id']], line=item['line']):
            raise ValueError(f"{item['id']}: mutation differs from historical edit")


def check_source(stage, root, plan, historical, sites):
    if mutate.digest(root) != plan['crates_sha256'] or tree_digest(root) != CORES[stage]:
        raise ValueError(f'{stage}: source digest mismatch')
    if executable_digest(root) != EXECUTABLE:
        raise ValueError(f'{stage}: executable source changed')
    hygiene = audit_static_hygiene(root)
    if not hygiene['passed'] or hygiene['total_requires'] != 49:
        raise ValueError(f'{stage}: hygiene or input requirements changed')
    for item in plan['mutants']:
        if context(root, item) != context(historical, sites[item['id']]):
            raise ValueError(f"{item['id']}: context mismatch")


def witnessed_sites():
    wave9.check()
    plan = json.loads(wave9.read(wave9.BUNDLE / 'ff4a16e.json', wave9.witness.PLAN))
    keys = {key for key, (a, b) in wave9.witness.EXPECTED.items() if a != b}
    if len(keys) != 22 or 'rsp-E7' in keys:
        raise ValueError('changed witness population')
    return {m['id']: m for m in plan['mutants'] if m['id'] in keys}


def check_results(plan, lines, expected):
    rows = mutate.checked_results(plan, lines)
    for key, row in rows.items():
        target = 'survived' if key in ('base-n64', 'base-history') else expected
        if row['verdict'] != target:
            raise ValueError(f"{key}: expected {target}, got {row['verdict']}")
    return len(rows) - 2


def check_coverage(before, after, edits):
    """Require exactly one directed edit in every function whose contract changed."""
    missing = []
    matched = set()
    for path in sorted(p for c in CRATES for p in (after / c / 'src').rglob('*.rt')):
        file = path.relative_to(after).as_posix()
        old = (before / file).read_text()
        new = path.read_text()
        if old == new:
            continue
        old_lines, new_lines = old.splitlines(), new.splitlines()
        original = scan_functions(strip_rust_comments_and_strings(old))
        candidate = scan_functions(strip_rust_comments_and_strings(new))
        for a, b in zip(original, candidate, strict=True):
            first = b['end_line'] - b['body_lines']
            old_header = old_lines[a['start_line'] - 1:a['end_line'] - a['body_lines']]
            if old_header == new_lines[b['start_line'] - 1:first]:
                continue
            hits = [m for m in edits if m['file'] == file and m['function'] == b['name']
                    and first < m['line'] <= b['end_line']]
            if len(hits) != 1:
                missing.append(f"{file}:{b['start_line']}")
            else:
                matched.add(hits[0]['id'])
    if missing or len(matched) != len(edits):
        raise ValueError(f'contract and fault coverage differ: {missing}')


def check(bundle=BUNDLE, sources=None):
    sites = witnessed_sites()
    wave9.read(bundle / 'full-proof.txt', PROOF_LOG)
    if sources:
        historical = sources / 'ff4a16e' / 'crates'
        if mutate.digest(historical) != wave9.witness.SOURCE:
            raise ValueError('historical source digest mismatch')
    counts = {}
    for stage, expected in [('before', 'survived'), ('after', 'killed')]:
        plan = json.loads(wave9.read(bundle / (stage + '.json'), PLANS[stage]))
        check_plan(plan, sites)
        if sources:
            check_source(stage, sources / stage / 'crates', plan, historical, sites)
        lines = wave9.read(bundle / (stage + '.jsonl'), STREAMS[stage]).splitlines()
        counts[stage] = check_results(plan, lines, expected)
    helpers = json.loads(wave9.read(bundle / 'helpers.json', PLANS['helpers']))
    if helpers['crates_sha256'] != plan['crates_sha256'] or len(helpers['mutants']) != 12:
        raise ValueError('helper controls differ from the hardened experiment')
    if sources:
        after = sources / 'after' / 'crates'
        for item in helpers['mutants']:
            context(after, item)
        check_coverage(sources / 'before' / 'crates', after, plan['mutants'] + helpers['mutants'])
    lines = wave9.read(bundle / 'helpers.jsonl', STREAMS['helpers']).splitlines()
    counts['helpers'] = check_results(helpers, lines, 'killed')
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path, default=BUNDLE)
    parser.add_argument('--sources', type=Path, help='parent of ff4a16e, before, after snapshots')
    args = parser.parse_args()
    try:
        counts = check(args.bundle, args.sources)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"Directed spent witnesses only. {counts['before']} survived before, {counts['after']} rejected after.")
    print(f"Separate helper faults rejected: {counts['helpers']}.")
    print('Compared source trees and executable projection.' if args.sources else 'Archived receipts only.')


if __name__ == '__main__':
    main()
