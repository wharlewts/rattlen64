"""Relocate the original fetch sample by exact executable body and statement."""
import argparse
from functools import lru_cache
import json
from pathlib import Path

from mutate import HERE, candidates, digest, scan_functions, strip_rust_comments_and_strings


@lru_cache(maxsize=None)
def bodies(root, file):
    source = strip_rust_comments_and_strings((root / file).read_text())
    lines = source.splitlines(True)
    for_fn = {}
    for fn in scan_functions(source):
        start = fn['end_line'] - fn['body_lines']
        end = fn['end_line']
        body = ''.join(lines[start:end])
        # The opening brace may move to its own line after a new contract.
        body = body[body.index('{'):]
        for line in range(start + 1, end + 1):
            for_fn[line] = (fn['name'], body, line - start)
    return for_fn


def site(root, row):
    return bodies(root, row['file']).get(row['line'])


def relocate(original, current):
    sample = json.loads((HERE / 'fetch-rerun-mutants.json').read_text())
    if digest(original) != sample['crates_sha256']:
        raise ValueError('use the crates from 8a05297')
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
    args = parser.parse_args()
    print(json.dumps(relocate(args.original, args.current), indent=1))
