"""Count dependency names reported by Maraca for n64 on an isolated source copy."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from audit_proofs import CRATES
from replay_core import tree_digest

ROOT = Path(__file__).resolve().parents[2]


def dependencies(folder):
    manifest = json.loads((folder / 'Rattle.json').read_text())
    name = 'rattlen64_' + folder.name
    deps = [d for d in manifest['crates'][name]['deps'] if d != 'std']
    packages = manifest.get('packages', {})
    if set(deps) != set(packages) or len(deps) != len(packages):
        raise ValueError('inconsistent package list')
    for dep in deps:
        sibling = dep.removeprefix('rattlen64_')
        if sibling not in CRATES or packages[dep]['path'] != '../' + sibling:
            raise ValueError('unexpected dependency path')
    return {d: packages[d]['path'] for d in deps}


def stage(root, out):
    before = tree_digest(root / 'crates')
    policy = (root / 'maraca.toml').read_text()
    (out / 'maraca.toml').write_text(policy.replace('mode = "strict"', 'level = "strict"'))
    for name in CRATES:
        target = out / 'crates' / name
        shutil.copytree(root / 'crates' / name, target, ignore=shutil.ignore_patterns('target'))
    if before != tree_digest(out / 'crates'):
        raise ValueError('staged source mismatch')
    for name in CRATES:
        folder = out / 'crates' / name
        deps = dependencies(folder)
        if deps:
            with (folder / 'maraca.toml').open('a') as stream:
                stream.write('\n[dependencies]\n')
                for dep, path in deps.items():
                    stream.write(f'{dep} = {{ path = "{path}" }}\n')
    return before


def count(report, level, expected):
    policy = report['policy_audit']
    if policy['policy_level'] != level or policy['seed_name'] != 'rattlen64_n64':
        raise ValueError('unexpected audit scope')
    result = {}
    for dep in policy['dependencies']:
        name = dep['name']
        if name in result or name not in expected:
            raise ValueError('unexpected or duplicate dependency')
        public = set(dep['pub_fns'])
        covered = set(dep['contract_fns']) & public
        calls = dep['called_fns']
        called = {r['fn_name'] for r in calls}
        missing = {r['fn_name'] for r in calls if not r['functionally_verified']}
        if not called <= public or any(r['dep_name'] != name for r in calls):
            raise ValueError('unrecognized called function')
        result[name] = dict(public=len(public), covered=len(covered), called=len(called),
                            called_covered=len(called - missing), gaps=sorted(public - covered))
    if not result or set(result) != set(expected):
        raise ValueError('incomplete dependency inventory')
    return result


def run(binary):
    version = subprocess.check_output([binary, '--version'], text=True).strip()
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        tree = stage(ROOT, out)
        folder = out / 'crates/n64'
        expected = dependencies(folder)
        reports = {}
        for level in ('strict', 'used_functional'):
            proc = subprocess.run([binary, 'audit', '--level', level, '--json'],
                                  cwd=folder, stdout=subprocess.PIPE, check=False)
            data = json.loads(proc.stdout)
            if type(data['passed']) is not bool or proc.returncode != int(not data['passed']):
                raise ValueError('audit outcome disagrees with exit status')
            reports[level] = data['passed'], count(data, level, expected)
    rows = reports['strict'][1]
    if rows != reports['used_functional'][1]:
        raise ValueError('audit inventories disagree')
    totals = {k: sum(r[k] for r in rows.values())
              for k in ('public', 'covered', 'called', 'called_covered')}
    return dict(tree=tree, version=version, binary=sha256(binary.read_bytes()).hexdigest(),
                policies={k: v[0] for k, v in reports.items()}, totals=totals, dependencies=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('maraca', type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.maraca.resolve(strict=True)), sort_keys=True, indent=2))
