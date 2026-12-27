"""Compile trusted local integer soft-float bodies and run exact-square controls."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--products', action='store_true', help='test normal operands with exact rational MUL/DIV controls')
    parser.add_argument('--subnormal', action='store_true', help='force at least one subnormal product or quotient operand')
    parser.add_argument('--full', action='store_true', help='all positive finite nonzero binary32 inputs')
    parser.add_argument('--build-only', type=Path, help='write a standalone executable for a worker')
    args = parser.parse_args()
    if args.subnormal and not args.products:
        parser.error('--subnormal requires --products')
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for module in ('lib', 'f64'):
            text = (HERE.parents[1]/'crates/bits/src'/(module+'.rt')).read_text()
            text = re.sub(r"(?m)^ghost \{ from [^{}]*\};\n", "", text)
            text = re.sub(r'(?m)^#!\[.*?\]\n|^ +ensures \{[^{}]*\}\n', '', text)
            if module == 'lib':
                text += '\n' + (HERE/('products.rs' if args.products else 'sqrt.rs')).read_text()
            (work/(module+'.rs')).write_text(text)
        subprocess.run([os.environ.get('RUSTC', 'rustc'), '--edition=2021', '-O',
                        '-C', 'overflow-checks=yes', 'lib.rs', '-o', 'sqrt'], cwd=work, check=True)
        if args.build_only:
            with args.build_only.open('xb') as out:
                out.write((work/'sqrt').read_bytes())
            args.build_only.chmod(0o700)
        else:
            subprocess.run([work/'sqrt'] + (['--full'] if args.full else [])
                           + (['--subnormal'] if args.subnormal else []), check=True)


if __name__ == '__main__':
    main()
