"""Run the clean LW miss and targeted faults in isolated copies of the console."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'tools/verify_cleanroom'))
from replay_core import tree_digest

FIELDS = 'pre word sign regs pc tag bytes others memory counters'.split()
LWA = '''        0x23 => {
            let p = if re { phys ^ 4 } else { phys };
            let v = vi_read_u32(n64, vaddr, p, cached);
            n64.cpu.write_gpr(rt, sign_ext32(v));'''
MEM = 'n64/src/mem.rt'
DC = 'cache/src/dcache.rt'
FILL = 'cache.fill_count = cache.fill_count.wrapping_add(1);'
# Each row requires the exact mismatching fields, with every other check true.
FAULTS = {
    'low-bit': (MEM, LWA, LWA.replace('sign_ext32(v)', 'sign_ext32(v ^ 1)'), ['word', 'regs']),
    'zero-extend': (MEM, LWA, LWA.replace('sign_ext32(v)', 'v as u64'), ['sign', 'regs']),
    'wrong-rt': (MEM, LWA, LWA.replace('write_gpr(rt,', 'write_gpr(rt ^ 1,'), ['word', 'sign', 'regs']),
    'skip-pc': ('n64/src/lib.rt', 'self.cpu.next_pc = next.wrapping_add(4);',
                'self.cpu.next_pc = next.wrapping_add(8);', ['pc']),
    'wrong-tag': (DC, 'line.tag = tag;', 'line.tag = tag ^ 1;', ['tag', 'counters']),
    'dirty': (DC, 'line.dirty = false;', 'line.dirty = true;', ['tag']),
    'tail-byte': (DC, 'line.data = data;', 'line.data = data; line.data[15] = 0;', ['bytes']),
    'neighbor': (DC, FILL, FILL + ' cache.dcache[idx ^ 1].dirty = false;', ['others']),
    'instruction': (DC, FILL, FILL + ' cache.icache[128].valid = false;', ['others']),
    'ram': (DC, FILL, FILL + ' rdram[0] = 1;', ['memory']),
    'double-fill': (DC, FILL, FILL.replace('add(1)', 'add(2)'), ['counters']),
}


def mutate(text, old, new):
    if text.count(old) != 1 or old == new:
        raise ValueError('expected one distinct implementation edit')
    return text.replace(old, new)


def check(result, expected):
    if result.returncode:
        raise RuntimeError(result.stderr[-2000:])
    values = ['clean_lw']
    for field in FIELDS:
        values.extend([field, 'false' if field in expected else 'true'])
    if result.stdout.splitlines() != [' '.join(values)]:
        raise ValueError(f'unexpected witness output: {result.stdout!r}')
    return result.stdout.strip()


def run(snapshot, name, entry, faults, validator):
    with tempfile.TemporaryDirectory(prefix='clean-miss-') as work:
        root = Path(work)
        shutil.copytree(snapshot, root / 'crates')
        tool = root / 'tools/lw_sw_witness'
        (tool / 'src').mkdir(parents=True)
        shutil.copy(HERE / 'Rattle.json', tool)
        shutil.copytree(HERE / 'proofs', tool / 'proofs')
        shutil.copy(HERE / entry, tool / 'src/main.rt')
        expected = []
        if name in faults:
            file, old, new, expected = faults[name]
            path = root / 'crates' / file
            path.write_text(mutate(path.read_text(), old, new))
        result = subprocess.run(['cargo-rattle', 'run'], cwd=tool, text=True, capture_output=True, timeout=300)
        return {'case': name, 'output': validator(result, expected)}


def campaign(entry='clean_miss.rt', faults=FAULTS, validator=check):
    with tempfile.TemporaryDirectory(prefix='clean-miss-source-') as work:
        snapshot = Path(work) / 'crates'
        shutil.copytree(ROOT / 'crates', snapshot, ignore=shutil.ignore_patterns('target'))
        cases = [run(snapshot, name, entry, faults, validator) for name in ['baseline', *faults]]
        return {'tree': tree_digest(snapshot),
                'witness_sha256': hashlib.sha256((HERE / entry).read_bytes()).hexdigest(),
                'cases': cases}


if __name__ == '__main__':
    print(json.dumps(campaign(), indent=2))
