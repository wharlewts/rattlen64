"""Check the recorded 30-case release. Offline consistency only, without a prover or console."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
from tempfile import TemporaryDirectory

from audit_proofs import CRATES
from check_dashboard import check, validate, validate_modules
from proof_jobs import write_inventory
from cache_mutations import ALL

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'docs/validation'
MUT = ROOT / 'tools/proof_mutation'
WIT = ROOT / 'tools/lw_sw_witness'
sys.path[:0] = [str(MUT), str(WIT), str(ROOT / 'tools/external_suites'), str(ROOT / 'tools/dp_paths')]
import mutate
import n64_replay
import proof_plan
from prove_repeat_lw import sources
import rdp_contracts
import run_clean_miss
import run_clean_store
import run_dirty_load
import run_dirty_store
import run_invalid
import test_clean_lw_results
import test_cached
import test_prove_cached
import test_dp_paths


def read(path):
    return json.loads(path.read_text())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_fixtures(tree):
    fixtures = [
        ('clean_miss', run_clean_miss, run_clean_miss.check),
        ('clean_store', run_clean_store, run_clean_store.check_store),
        ('dirty_load', run_dirty_load, run_dirty_load.check_dirty),
        ('dirty_store', run_dirty_store, run_dirty_store.check_store),
        ('invalid', run_invalid, run_invalid.check_invalid),
    ]
    controls = 0
    for name, module, validator in fixtures:
        record = read(WIT / (name.replace('_', '-')+'-results.json'))
        require(record['tree'] == tree, f'{name} source mismatch')
        require(record['witness_sha256'] == sha256((WIT/(name+'.rt')).read_bytes()).hexdigest(),
                f'{name} fixture mismatch')
        expected = dict(baseline=[], **{key: spec[-1] for key, spec in module.FAULTS.items()})
        for row in record['cases']:
            output = row['output']
            lines = output if isinstance(output, str) else '\n'.join(output)
            # Feed the captured lines through the same field-by-field parser.
            validator(SimpleNamespace(stdout=lines, returncode=0), expected.pop(row['case']))
        require(not expected, f'{name} incomplete')
        controls += len(module.FAULTS)
    require(controls == 61, 'unexpected replacement control count')
    return controls


def check_sample(base):
    sample = read(MUT/'fetch-rerun-mutants.json')
    rows = mutate.checked_results(sample, (MUT/'pinned-release.jsonl').read_text().splitlines())
    # The native N64 witnesses predate the RDP contract revisions.
    # Reconstruct their exact source and check both mutation and proof digests.
    with TemporaryDirectory() as tmp:
        out = Path(tmp)
        rdp_contracts.verify(base, out)
        initial = read(DATA/'rdp-initial-audit.json')
        validate(initial, write_inventory(out/'candidate', out))
        validate_modules(initial['replay'])
        manual = proof_plan.plan(out/'release')
        require(manual['mutants'] == proof_plan.plan(base)['mutants'], 'changed deliberate edits')
    jobs = mutate.checked_results(manual, (MUT/'bugs-release.jsonl').read_text().splitlines())
    for results in (rows, jobs):
        for key in ('base-n64', 'base-history'):
            require(results.pop(key)['verdict'] == 'survived', f'failed {key}')
    require(all(r['verdict'] == 'killed' for r in jobs.values()), 'deliberate edit survived')
    behavior = list(map(json.loads, (WIT/'mutant-results.jsonl').read_text().splitlines()))
    require(Counter(r['id'] for r in behavior) == Counter(['unmodified', *jobs]), 'wrong witness set')
    require(all(r['verdict'] == 'violates' and r['cases'] if r['id'] in jobs else not r['cases']
                for r in behavior), 'missing behavioral difference')
    native = read(MUT/'n64-release.json')
    require(native['crates_sha256'] == manual['crates_sha256'], 'native witness tree mismatch')
    require(native['witnesses'].keys() == n64_replay.EXPECTED.keys(), 'wrong N64 witness set')
    for site in n64_replay.relocate(base):
        key = site['id']
        obs = native['witnesses'][key]
        require(all(site[k] == obs[k] for k in ('line', 'function')), f'moved {key}')
        require(obs['original'] == n64_replay.EXPECTED[key] != obs['mutated'], f'bad {key}')
    survivors = sorted(k for k in native['witnesses'] if rows[k]['verdict'] == 'survived')
    require(survivors == ["n64-N3", "n64-N5"], 'changed N64 survivors')
    for key in read(MUT/'equivalent.json'):
        require(rows.pop(key)['verdict'] == 'survived', f'inconsistent exclusion {key}')
    totals = Counter(row['verdict'] for row in rows.values())
    require(totals == dict(killed=53, survived=54, invalid=2), 'changed sample verdicts')
    return totals


# This historical release predates two standalone input changes and the
# audio, video, RDP, bus and DMA contract updates. Verify all other source bytes against that release.
# The current dashboard independently covers the complete tree on disk.
RECORDED_TREE = "505dd83c4e05928aa02c1132e4817c12b3a91980f6a2c266b96876dd7b1e50de"
RECORDED_FIXTURES = {
    "rdp/src/cmd.rt": "c91c8a6a8ac977aaeab197cf108a70de1219c93e21b4ad113ed7853f273a2fda",
    "rdp/src/lib.rt": "f36544fd67a8b8811ee71b56fc587c957b471fcf1929e7bb86c8d766a179a678",
    "rdp/src/mmio.rt": "12964a303d9256c89adfad925c7036197e6d6a59c75fdbed09831b78795db5f6",
    "vi_ai/src/coverage.rt": "362a020339bce0e14d3c0f97ea41882869513f79584ad3d251139f0eaa3f8a07",
    "vi_ai/src/vi.rt": "cdfba3f3335b0c7d67246d24d824199a2f1ee1c82325e52cc7c3cb23d9f5cbac",
    "n64/src/ports.rt": "9f8074c17ba405cf1e509d5a27949220dc17e7ea0f649e5c58bccac9377a7d3c",
    "bus/proofs/Lib.antt": "f6f3ce3c97c2ffb67078b3476914c0cf114f86a3a5dac9f9d65c71c3878a60e9",
    "bus/src/regs.rt": "44a595c50549842a7fff10af62096cb0ee26c241ad7549e3415ff4ae1574dedc",
    "vi_ai/src/ai.rt": "cfd6d8a70cbf69601eea4b5cec1e59d142810b1f721ea939e84b664cef300f06",
    "bits/tests/diff_softfloat.py": "b420d766cb6368dbfefb6185be2a3e6b8bf39107ef4105c36fc303d7c55705f0",
    "bits/tests/softfloat_selftest.rt": "d812c1dd6c6ee04fd4a62d70ebae2e4745395964926740ea9912a3277d07c970",
}


def recorded_digest(root):
    digest = sha256()
    for crate in sorted(CRATES):
        for path in sorted((root / crate).rglob("*")):
            rel = path.relative_to(root)
            if not path.is_file() or "target" in rel.parts:
                continue
            name = rel.as_posix()
            digest.update(name.encode() + bytes(1))
            archived = RECORDED_FIXTURES.get(name)
            digest.update(bytes.fromhex(archived) if archived else sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def main():
    audit = read(DATA/'console-audit.json')
    check(ROOT/'crates', audit, DATA/'console-functions.csv')
    current = audit['replay']['crates_sha256']
    require(read(DATA/'dependency-coverage.json')['tree'] == current, 'coverage source mismatch')
    with TemporaryDirectory() as tmp:
        base, _ = sources(Path(tmp))
        tree = recorded_digest(base)
        seeded = check_sample(base)
    require(tree == RECORDED_TREE, '30-case release source mismatch')
    cache = read(DATA/'cache-release-controls.json')
    require(cache['tree'] == tree and cache['baseline']['exit'] == 0
            and cache['baseline']['status'] == 'candidate', 'cache baseline')
    require(Counter(x['name'] for x in cache['cases']) == Counter(list(ALL)), 'cache case set')
    require(all(x['exit'] == 101 and x['rejected'] is True for x in cache['cases']), 'cache verdict')
    print(json.dumps(dict(current=current, recorded=tree, cache=len(ALL), variations=check_fixtures(tree),
                          seeded=seeded), indent=2))
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_clean_lw_results)
    require(read(WIT/"cached-results.json")["tree"] == tree, "cached replacement source mismatch")
    require(read(WIT/'cached-proof-results.json')['tree'] == tree, 'cached proof source mismatch')
    for module in (test_cached, test_prove_cached, test_dp_paths):
        suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
    if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        raise SystemExit(1)


if __name__ == '__main__':
    main()
