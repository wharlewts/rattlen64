"""Relocate the two published hand-written mutation sets onto this source tree."""
import json
import sys
from run_mutants import ROOT, locate

sys.path.insert(0, str(ROOT / 'tools/proof_mutation'))
from mutate import digest


def plan():
    crates = ROOT / 'crates'
    mutations = []
    for group in ('lw-sw', 'fetch'):
        path = ROOT / 'tools/proof_mutation' / (group + '-mutants.json')
        for bug in json.loads(path.read_text())['mutants']:
            source = (crates / bug['file']).read_text()
            mutations.append(dict(bug, line=1 + locate(source, bug)))
    if len(mutations) != 25 or len(set(m['id'] for m in mutations)) != 25:
        raise ValueError('expected 25 distinct deliberate changes')
    return dict(seed=None, note='Hand-written controls relocated by function and opcode.',
                crates_sha256=digest(crates), mutants=mutations)


if __name__ == '__main__':
    print(json.dumps(plan(), indent=2))
