"""Check the independent Wave 9 reconstructions. Never certify an original run."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import tempfile

import mutate
import wave9_witness as witness

HERE = Path(__file__).resolve().parent
BUNDLE = HERE / 'wave9'
# SHA-256 of the plan and the raw worker stream, paired by source revision.
PANELS = {
    '36c3806': ('a0f2ddb294ea0520a1e8da6331356c146948be3989cb6f5b80fc5013795ce228',
                '854858fc1699d7ca7aa9ece202b44f05b4faecc1678ab25f093e694434af4db8'),
    '2a0406f': ('be180249eb9ee02be6738eaade9cbcc2616fdf2711f6754faa97a8b3cf84afb2',
                'aadbb416b155301b5eeabfbb6509083e296cab8a86efdb6a08fe66f2baade619'),
    'ff4a16e': (witness.PLAN,
                '7d96b161c1b5f48802acc2ebd09e5f1e4215e20e4b82d2e29a917403fe3c5c5b'),
}
OBSERVATIONS = '11bc35f50605aedbb1dd0e85a4df6d93bd1c4e9ced8f8ae81b3ca808377d4e27'
REPEAT = 'a8c671a48989c3bac192b7362f25a834603ef290c272827fa360a50748c7f4da'
REVIEW = '9f10534f36ffb04a4ba801b196f56983b473f6348d9d7efae18ee703dd2ceacb'
OUTCOMES = ('killed', 'survived', 'equivalent', 'invalid', 'timeout')


def read(path, pinned):
    data = path.read_bytes()
    if sha256(data).hexdigest() != pinned:
        raise ValueError(f'{path.name}: digest mismatch')
    return data.decode()


def inventory(plan, lines):
    rows = mutate.checked_results(plan, lines)
    for key in ('base-history', 'base-n64'):
        if rows[key]['verdict'] != 'survived':
            raise ValueError(f'{key}: failed control')
    ledger = {crate: defaultdict(list) for crate in mutate.CRATES}
    for item in plan['mutants']:
        key = item['id']
        ledger[item['crate']][rows[key]['verdict']].append(key)
    return ledger


def check_witnesses(ledger, lines):
    survivors = {key for counts in ledger.values() for key in counts['survived']}
    if survivors != witness.EXPECTED.keys():
        raise ValueError('survivors differ from the witnessed set')
    records = {}
    for row in map(json.loads, lines):
        key = row['id']
        if key in records or key not in survivors | {'control'}:
            raise ValueError(f'duplicate or unexpected witness {key}')
        stdout = ''.join(f'{name} {v}\n' for name, v in row['values'].items())
        if sha256(stdout.encode()).hexdigest() != row['stdout_sha256']:
            raise ValueError(f'{key}: stdout digest mismatch')
        witness.values(key, stdout)
        records[key] = row
    if records.keys() != survivors | {'control'}:
        raise ValueError('incomplete witness coverage')
    return records


def check_sources(crates, plan, pinned, records):
    if mutate.digest(crates) != plan['crates_sha256']:
        raise ValueError('source digest mismatch')
    with tempfile.TemporaryDirectory(prefix='wave9-check-') as directory:
        root = Path(directory)
        out = root / 'plan.json'
        mutate.gen(argparse.Namespace(crates=crates, seed=plan['seed'], count=9, out=out))
        read(out, pinned)
        by_id = {m['id']: m for m in plan['mutants']}
        for key, row in records.items():
            work = root / key
            witness.prepare(work, crates, None if key == 'control' else by_id[key])
            if mutate.digest(work) != row['source_sha256']:
                raise ValueError(f'{key}: witness source digest mismatch')


def compare_witnesses(bundle, ledger):
    original = check_witnesses(ledger, read(bundle / 'witness.jsonl', OBSERVATIONS).splitlines())
    repeat = check_witnesses(ledger, read(bundle / 'repeat.jsonl', REPEAT).splitlines())
    for key, row in original.items():
        for field in ('source_sha256', 'stdout_sha256', 'values'):
            if row[field] != repeat[key][field]:
                raise ValueError(f'{key}: repeat changed {field}')
    reviewed = json.loads(read(bundle / 'reviewed-eq.json', REVIEW))
    unchanged = {key for key, (a, b) in witness.EXPECTED.items() if a == b}
    if reviewed.keys() != unchanged:
        raise ValueError('equivalence review differs from witnessed changes')
    return original


def check(bundle=BUNDLE, sources=None):
    results = {}
    for rev, (plan_hash, log_hash) in PANELS.items():
        plan = json.loads(read(bundle / (rev + '.json'), plan_hash))
        lines = read(bundle / (rev + '.jsonl'), log_hash).splitlines()
        results[rev] = inventory(plan, lines)
        records = {}
        if rev == 'ff4a16e':
            records = compare_witnesses(bundle, results[rev])
        if sources:
            check_sources(sources / rev / 'crates', plan, plan_hash, records)
    return results


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--bundle', type=Path, default=BUNDLE)
    cli.add_argument('--sources', type=Path, help='parent of <revision>/crates snapshots')
    args = cli.parse_args()
    print('Original manifests unverified. Historical reconstructions only. Release gate open.')
    try:
        panels = check(args.bundle, args.sources)
    except (ValueError, OSError) as exc:
        cli.error(str(exc))
    for rev, ledger in panels.items():
        print(rev, ' '.join(OUTCOMES))
        for crate, counts in ledger.items():
            print(crate, *(len(counts[v]) for v in OUTCOMES))
        print('total', *(sum(len(c[v]) for c in ledger.values()) for v in OUTCOMES))


if __name__ == '__main__':
    main()
