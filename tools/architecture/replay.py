"""Turn a fresh guest trace into finite AnTT checks against the reference projection."""
import argparse
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
MOD = 1 << 64
PC = 0xffffffffa0001008


def decode(line):
    fields = line.split()
    if len(fields) != 30:
        raise ValueError('guest trace width')
    return [int({'true': '1', 'false': '0'}.get(s, s)) for s in fields]


def projection(row):
    (case, _, _, clock, pc, _, dest, _, current, valid, issued, stale,
     count, _, word, _, mi, r9, r20, vi, _, ai, _, _, *_) = row
    if not valid:
        raise ValueError('LL did not issue')
    return (f'record {{ pc = {pc}; rt = {r20}; word = {word}; '
            f'dest = {dest}; age = live {(clock-issued) % MOD}; stale = {stale}; '
            f'current = {current}; count = {count}; vi = {vi}; ai = {ai}; mi = {mi} }}')


def declarations(lines):
    rows = list(map(decode, lines))
    keys = [(case, wrap, step) for wrap in range(2) for case in range(5) for step in range(4)]
    if [tuple(row[:3]) for row in rows] != keys:
        raise ValueError('trace identity or order')
    out = []
    for row in rows:
        case, wrap, step = row[:3]
        issued = MOD - 1 if wrap else 2
        immediate = case in (0, 4)
        dest = 513 if immediate and step == 2 else 512 if step == 3 else 0
        expected = [(issued + step) % MOD, PC + 4*step, 0, dest, 0,
                    512 if step else 513, 1, issued if step else issued-1,
                    513 if step else 0xffffffff, step+2, 29-step, int(case == 2 and step >= 2),
                    1, 0, 0, int(case != 1 or step < 2), (step+2)*5, 0, 0, 0, PC + 4*step + 4,
                    0xffffffff80000000, 3, 2 if step else 1, int(step > 0), 1, 0]
        if row[3:] != expected:
            raise ValueError(f'guest mismatch {case=} {wrap=} {step=} {row[3:]} != {expected}')
        if case not in (1, 2) or not step:
            continue
        op = 'lw' if case == 1 else 'sw'
        name = f'{op}_{wrap}_{step}'
        expr = ['', '(entry 1)', f'memory {op} (entry 1)', f'Next {op} (entry 1)'][step]
        # The initial register comes from the fixed guest, never the trace.
        out.append(f'pub obs_{name} : Rel ({expr}) ({projection(row)})\n'
                   f'obs_{name} = λ i. {expr}\n')
    return '\n'.join(out)


def replay(trace, out):
    out.mkdir()
    for file in ('Lib.antt', 'antt-project.json'):
        (out / file).write_bytes((HERE / 'phase' / file).read_bytes())
    src = out / 'Lib.antt'
    text = src.read_text() + '\n' + declarations(trace.read_text().splitlines())
    src.write_text(text)
    def run(*cmd, stdout=None):
        return subprocess.run(cmd, cwd=out, check=True, stdout=stdout)
    run('antt', 'check', '--no-cache', 'Lib.antt')
    with (out / 'phase.core.antt').open('wb') as core:
        run('antt', 'print', '--no-cache', 'Lib.antt', stdout=core)
    run('antt-core', '--kernel', 'both', '--allow-native-ext', 'nat', 'phase.core.antt')
    # Deliberately discard age. Require a specific witness failure.
    bad = text.replace('select (live (suc zero)) old now = old',
                       'select (live (suc zero)) old now = now')
    src.write_text(bad)
    try:
        result = subprocess.run(['antt', 'check', '--no-cache', 'Lib.antt'], cwd=out,
                                text=True, stderr=subprocess.STDOUT, stdout=subprocess.PIPE)
        (out / 'erasure.log').write_text(result.stdout)
        if result.returncode != 1 or "BoundaryMismatch: in `twin_stale`" not in result.stdout:
            raise RuntimeError(result.stdout[:600])
    finally:
        src.write_text(text)
    print('Age erasure rejected at twin_stale')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    replay(args.trace, args.output.resolve())
