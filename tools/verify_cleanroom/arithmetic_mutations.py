"""Run concrete witnesses separately from theorem-refusal classification."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from transition_mutations import CASES, ROOT, mutate, tree_digest

# Exact squares and exact quotient. All three baseline flags are zero.
WITNESSES = {
    'f32_sqrt_ex': ('f32_sqrt_ex(0x40800000, 0, false)', 0x40000000),
    'f64_sqrt_ex': ('f64_sqrt_ex(0x4010000000000000, 0, false)', 0x4000000000000000),
    'f32_div_ex': ('f32_div_ex(0x3f800000, 0x3f800000, 0, false)', 0x3f800000),
}


def run(folder, expression):
    src = folder/'bits/src'
    for name in ('lib', 'f64'):
        text = (src/(name+'.rt')).read_text()
        text = re.sub(r'(?m)^ghost \{ from [^{}]*\};\n', '', text)
        text = re.sub(r'(?m)^#!\[.*?\]\n|^ +ensures \{[^{}]*\}\n', '', text)
        if name == 'lib':
            text += '\nfn main() { let (v, f) = '+expression+'; println!("{} {}", v, f); }\n'
        (src/(name+'.rs')).write_text(text)
    subprocess.run([os.environ.get('RUSTC', 'rustc'), '--edition=2021', '-C', 'overflow-checks=yes',
                    'lib.rs', '-o', 'witness'], cwd=src, check=True)
    return list(map(int, subprocess.check_output([src/'witness'], text=True).split()))


def check():
    report = dict(tree=tree_digest(ROOT), cases=[])
    for number, case in enumerate(CASES, 47):
        function = case[2]
        if function not in WITNESSES:
            continue
        expression, bits = WITNESSES[function]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            shutil.copytree(ROOT/'bits/src', path/'bits/src')
            baseline = run(path, expression)
            if baseline != [bits, 0]:
                raise ValueError(f'unexpected baseline {function} {baseline}')
            mutate(path, case)
            changed = run(path, expression)
            if baseline == changed:
                raise ValueError(f'mutant survived {function}')
            report['cases'].append(dict(control=f'T{number}', expression=expression,
                                        baseline=baseline, mutated=changed))
    if len(report['cases']) != len(WITNESSES) or tree_digest(ROOT) != report['tree']:
        raise ValueError('source drift or incomplete controls')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps(check(), indent=2))
