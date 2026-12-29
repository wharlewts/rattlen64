"""Build isolated native N64::step checks for the outgoing Count sample."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCE = Path('crates/n64/src/cop0_ops.rt')
MUTATIONS = {
    'no-count-wait': ('n64.cop0.count_write_clocks == 0 && ', ''),
    'no-compare-wait': (' && n64.cop0.compare_write_clocks == 0', ''),
    'legacy': ('n64.power_on.pipeline_timing && rd ==', 'rd =='),
    'incoming': ('n64.cop0.count == n64.cop0.compare', 'val as u32 == n64.cop0.compare'),
    'wrong-register': ('rd == rattlen64_cop0_tlb::COP0_COUNT', 'rd == 11'),
}
CASES = ('original', 'short', 'stall', 'sample', 'gated', *MUTATIONS)
REPORT = re.compile(
    r'mt=(\d+) dmt=(\d+) relatch=(true|false) inhibit=(true|false) clear=(true|false) '
    r'branch=(true|false) dbranch=(true|false) irq=(true|false) fault=(true|false) other=(true|false)\n'
)


def install(path, model):
    if model not in CASES:
        raise ValueError('unknown variant')
    if model == 'original':
        return
    name = 'sample' if model in MUTATIONS else model
    subprocess.run(['git', 'apply', HERE/f'restore-{name}.patch'], cwd=path, check=True)
    if model in MUTATIONS:
        src = (path/SOURCE).read_text()
        old, new = MUTATIONS[model]
        if src.count(old) != 1:
            raise ValueError('mutation anchor changed')
        (path/SOURCE).write_text(src.replace(old, new))


def check(model, output):
    m = REPORT.fullmatch(output)
    if m is None or model not in CASES:
        raise ValueError('unrecognized test result')
    mt, dmt = map(int, m.groups()[:2])
    checks = tuple(v == 'true' for v in m.groups()[2:])
    old = (False, True, False, False, False, False, True, True)
    clean = (True,) * 8
    expect = {
        'original': (28, 28, old),
        'incoming': (28, 28, old),
        'wrong-register': (28, 28, old),
        'short': (432, 432, old),
        'stall': (432, 432, clean),
        'sample': (0, 0, clean),
        'gated': (0, 28, (True,) * 4 + (False,) + (True,) * 3),
        'legacy': (0, 0, clean[:-1] + (False,)),
        'no-count-wait': (16, 16, clean),
        'no-compare-wait': (16, 16, clean),
    }
    if (mt, dmt, checks) != expect[model]:
        raise ValueError(f'{model} unexpected outcome {output!r}')


def validate_trace(model, output):
    lines = output.splitlines(keepends=True)
    if len(lines) != 865:
        raise ValueError('expected two 432-step matrices and a summary')
    check(model, lines[-1])
    hashes = [sha256(''.join(lines[i:i+432]).encode()).hexdigest() for i in (0, 432)]
    if model in ('gated', 'original'):
        mt = {
            'original': '9249d44c69cb735de8752f54f27217d80c371a5eea51252431dc5d47c9064151',
            'gated': '6d9b21f2d23543671e57dd643c5431f95d2aa40d8c1c03ed90d4d95bf860b76b',
        }
        dmt = '89057d6c810aa95be8d675c5b5e76274e91e8fe7eee53c87e7acff46005a9287'
        if hashes != [mt[model], dmt]:
            raise ValueError('dispatch trace changed')
    return dict(result=lines[-1].strip(), mt=hashes[0], dmt=hashes[1])


def run(model, *, current=False):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copytree(ROOT/'crates', root/'crates',
                        ignore=shutil.ignore_patterns('target', '.git', '__pycache__'))
        shutil.copy2(ROOT/'maraca.toml', root)
        target = root/'tools/nemu64_runner'
        (target/'src').mkdir(parents=True)
        shutil.copy2(ROOT/'tools/nemu64_runner/Rattle.json', target)
        harness = (HERE/'restore_transition.rs').read_text()
        source = '#![dialect(Rust)]\n#![targets("x86_64-linux")]\n'
        for name in ('one', 'matrix', 'main'):
            harness = harness.replace(f'fn {name}(', f'#[unconfined]\nfn {name}(')
        source += harness
        (target/'src/main.rt').write_text(source)
        if not current:
            install(root, model)
        env = dict(os.environ, CARGO_BUILD_JOBS='1', RAYON_NUM_THREADS='1',
                   ANTT_CACHE_DIR=str(root/'cache'))
        subprocess.run(['cargo-rattle', 'build', '--release', '--offline', '-j', '1'],
                       cwd=target, env=env, check=True, timeout=180)
        exe = target/'target/release/nemu64_runner'
        output = subprocess.check_output([exe], cwd=target, timeout=60, text=True)
        return dict(model=model, **validate_trace(model, output),
                    exe=sha256(exe.read_bytes()).hexdigest(),
                    source=sha256((root/SOURCE).read_bytes()).hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs', type=int, default=1)
    parser.add_argument('--current', choices=('original', 'gated'),
                        help='test the current checkout directly against this expectation')
    args = parser.parse_args()
    if args.current:
        print(json.dumps(run(args.current, current=True)))
        raise SystemExit(0)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for receipt in pool.map(run, CASES):
            print(json.dumps(receipt), flush=True)
