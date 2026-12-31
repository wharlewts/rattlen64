"""Observe synthetic states in isolated copies of the spent Wave 9 panel."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import mutate

HERE = Path(__file__).resolve().parent
SOURCE = '2ea5c9903ba4f12e6a61df71f2587ba88269a6152375d8b0d4db62cb95c3412b'
PLAN = '471654a2263b50eda7e5cb52ea3425265a192b954a238a50aecf1f9044211071'
# (original value, value after this edit only). See wave9.md for rsp-E7.
EXPECTED = {
    'bus-E1': (0, 2), 'bus-E2': (64, 0), 'bus-E3': (42, 0),
    'cop0_tlb-E6': (0, 1), 'cache-E1': (0, 1), 'cache-E6': (1, 0),
    'rdp-E5': (8, 0), 'pif-E1': (42, 0), 'pif-E3': (0, 128),
    'pif-E8': (3904390781, 0), 'vi_ai-E8': (1, 0),
    'vr4300-E1': (42, 0), 'vr4300-E2': (0, 12), 'vr4300-E5': (0, 1),
    'rsp-E2': (65535, 255), 'rsp-E3': (256, 0), 'rsp-E7': (65280, 65280),
    'rsp-E8': (0, 1), 'rsp-E9': (0, 1),
    'n64-E1': (42, 0), 'n64-E2': (0x12345678, 0),
    'n64-E3': (256, 16), 'n64-E8': (35, 31),
}
# Expose the same entry points for control and edits, in scratch only.
PUBLIC = {
    'rsp/src/lib.rt': ('mod scalar;', 'mod valu;', 'mod vls;'),
    'rsp/src/valu.rt': ('fn exec_vcl(', 'fn exec_vch('),
    'n64/src/lib.rt': ('mod pipeline;',),
    'n64/src/rsp_ops.rt': ('fn rsp_dma_rdram_to_sp_live(',),
    'n64/src/mem.rt': ('fn vi_read_u32(',),
    'n64/src/rdp_ops.rt': ('fn rdp_exec_fill_rect(',),
    'pif/src/controller.rt': ('fn pak_transfer(',),
}


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


def load_plan(path, crates):
    if mutate.digest(crates) != SOURCE:
        raise ValueError('wrong Wave 9 source digest')
    data = path.read_bytes()
    if sha256(data).hexdigest() != PLAN:
        raise ValueError('wrong Wave 9 plan digest')
    return json.loads(data)


def prepare(work, crates, edit):
    tree = work / 'crates'
    shutil.copytree(crates, tree, ignore=shutil.ignore_patterns('target'))
    if mutate.digest(tree) != SOURCE:
        raise ValueError('source changed while copying')
    if edit:
        path = tree / edit['file']
        lines = path.read_text().splitlines(True)
        index = edit['line'] - 1
        if lines[index] != edit['before']:
            raise ValueError('mutation site changed')
        lines[index] = edit['after']
        path.write_text(''.join(lines))
    for name, items in PUBLIC.items():
        path = tree / name
        text = path.read_text()
        for item in items:
            if text.count('\n' + item) != 1:
                raise ValueError(f'ambiguous witness entry point {item}')
            text = text.replace('\n' + item, '\npub ' + item)
        path.write_text(text)

    package = work / 'tools/wave9_witness'
    (package / 'src').mkdir(parents=True)
    manifest = (HERE.parent / 'lw_sw_witness/Rattle.json').read_text()
    spec = json.loads(manifest.replace('lw_sw_witness', 'wave9_witness'))
    spec['crates']['wave9_witness']['deps'] = ['std', *spec['packages']]
    (package / 'Rattle.json').write_text(json.dumps(spec, indent=2) + '\n')
    shutil.copyfile(HERE / 'wave9_witness.rt', package / 'src/main.rt')
    return package


def values(key, output):
    pairs = [line.split() for line in output.splitlines() if line.strip()]
    expected = {k: str(pair[int(k == key)]) for k, pair in EXPECTED.items()}
    if len(pairs) != len(expected) or dict(pairs) != expected:
        raise ValueError(f'unexpected observations for {key}: {output}')
    return {k: int(v) for k, v in pairs}


def observe(crates, edit):
    key = edit['id'] if edit else 'control'
    with tempfile.TemporaryDirectory(prefix='wave9-') as tmp:
        work = Path(tmp)
        package = prepare(work, crates, edit)
        source = mutate.digest(work)
        env = dict(os.environ, ANTT_CACHE_DIR=str(work / 'cache'))
        env.pop('CARGO_TARGET_DIR', None)
        subprocess.run(['cargo-rattle', 'build', '--release'], cwd=package,
                       env=env, check=True, timeout=600, stdout=subprocess.DEVNULL)
        exe = package / 'target/release/wave9_witness'
        raw = subprocess.check_output([exe], timeout=30)
        return dict(id=key, source_sha256=source, binary_sha256=file_hash(exe),
                    stdout_sha256=sha256(raw).hexdigest(), values=values(key, raw.decode()))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--crates', type=Path, required=True)
    cli.add_argument('--plan', type=Path, required=True)
    cli.add_argument('--workers', type=int, default=2)
    cli.add_argument('--control-only', action='store_true')
    args = cli.parse_args()
    plan = load_plan(args.plan, args.crates)
    print(json.dumps(observe(args.crates, None)), flush=True)
    if args.control_only:
        return
    edits = [m for m in plan['mutants'] if m['id'] in EXPECTED]
    with ThreadPoolExecutor(args.workers) as pool:
        for result in pool.map(lambda m: observe(args.crates, m), edits):
            print(json.dumps(result), flush=True)


if __name__ == '__main__':
    main()
