"""Relocate the original fetch sample by exact executable body and statement."""
import argparse
from functools import lru_cache
import json
from pathlib import Path

from mutate import HERE, candidates, digest, scan_functions, strip_rust_comments_and_strings


@lru_cache(maxsize=None)
def bodies(raw):
    source = strip_rust_comments_and_strings(raw)
    lines = source.splitlines(True)
    original = raw.splitlines()
    for_fn = {}
    for fn in scan_functions(source):
        start = fn['end_line'] - fn['body_lines']
        end = fn['end_line']
        # Documentation can move outside a function to keep its proof readable.
        # Discard only standalone line comments and retain executable offsets.
        kept = [i for i in range(start, end)
                if lines[i].strip() or not original[i].lstrip().startswith('//')]
        body = ''.join(lines[i] for i in kept)
        # The opening brace may move to its own line after a new contract.
        body = body[body.index('{'):]
        for offset, i in enumerate(kept, start=1):
            for_fn[i + 1] = (fn['name'], body, offset)
    return for_fn


def site(root, row):
    return bodies((root / row['file']).read_text()).get(row['line'])


def relocate(original, current, plan=None):
    source = plan if plan is not None else HERE / 'fetch-rerun-mutants.json'
    sample = json.loads(source.read_text())
    # The archived generator also hashed standalone soft-float tests.
    # The published snapshot replaces those fixtures. Pin it separately.
    synthetic = 'a9950738bddbcb44989f0e91170b32025ae9c145d722f9762b442a51df2b49c4'
    accepted = {sample['crates_sha256']}
    if plan is None:
        accepted.add(synthetic)
    if digest(original) not in accepted:
        raise ValueError('original crates do not match the mutation plan')
    pools = {}
    for row in sample['mutants']:
        crate = row['crate']
        if crate not in pools:
            pools[crate] = [r for _, r in candidates(current, crate)]
        identity = site(original, row)
        keys = ('file', 'function', 'before', 'after')
        matches = [r for r in pools[crate] if all(row[k] == r[k] for k in keys)
                   and identity is not None and site(current, r) == identity]
        if len(matches) != 1:
            raise ValueError(f"{row['id']}: {len(matches)} identical sites")
        # Keep the original strata, including when the function gained a contract.
        row['line'] = matches[0]['line']
    sample['crates_sha256'] = digest(current)
    return sample


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original', type=Path)
    parser.add_argument('current', type=Path)
    parser.add_argument('--plan', type=Path, help='use an exact source-matched sample')
    args = parser.parse_args()
    print(json.dumps(relocate(args.original, args.current, args.plan), indent=1))
