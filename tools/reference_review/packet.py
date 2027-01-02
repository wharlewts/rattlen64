"""Rebuild or verify the untimed reference review inventory. No acceptance path."""
import argparse
from collections import Counter
from enum import Enum
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'tools/verify_cleanroom'))
from cache_mutations import ALL
from replay_core import tree_digest

# The annotations below were mapped to these sources. Drift requires remapping.
PINS = {
    'crates/n64/specs/Lib.antt': '66f6f2d2b9ce1e244fb920b496e3a7ac4378ae7b25937be0e41978ac18927616',
    'crates/n64/src/lib.rt': '884603c4918f9ca1203522751a6a9b606f07e8e71fe18c952439ef116ae199cf',
}
FETCH = ('uncached', 'hit', 'miss')
DATA = ('uncached', 'hit', 'clean', 'invalid', 'dirty')
IMM = {'addiu': 9, 'andi': 12, 'ori': 13, 'xori': 14, 'lui': 15, 'daddiu': 25}


class Claim(str, Enum):
    FRAME = 'preserved'
    STEP = 'transition'
    GUARDED = 'only_if_victim_base_below_0x03F00000'
    REFILL = 'transition_using_post_rdram'
    OPEN = 'unstated'


def fields(op, fetch, data, repeat):
    frame, step, gap = Claim.FRAME, Claim.STEP, Claim.OPEN
    ram = step if data == 'dirty' or (op == 'sw' and data == 'uncached') else frame
    mode = gap if data in ('dirty', 'uncached') else frame
    regs = frame if op == 'sw' else step
    dcache = frame if data in ('none', 'uncached') or (data == 'hit' and op == 'lw') else step
    if repeat:
        ram = mode = Claim.GUARDED
        dcache = Claim.REFILL
        if op == 'lw':
            regs = Claim.REFILL
    return {
        'gpr[0]': step, 'gpr[1..31]': regs,
        'cpu.exc_raised': step if op in IMM else gap, 'cpu.branch_pc,cpu.cop0': gap,
        'pc,next_pc,in_delay_slot': step,
        'hi,lo,fpr,fcsr,ll_bit': frame, 'cop0.status,config': frame, 'tlb,rsp': frame,
        'icache.lines': step if fetch == 'miss' else frame,
        'dcache.lines': dcache,
        'rdram': ram, 'mi.mode': mode, 'cop0.other': gap, 'mi.other': gap,
        'rdp,pi,si,vi,ai,pif': gap, 'cop2_latch': gap, 'cop0_hazards': gap,
    }


def clauses(op, fetch, data, repeat):
    if op in IMM:
        return ['step_imm6_fetch_uncached']
    prefix = f'step_{op}_fetch_{fetch}_data_'
    grouped = f'step_fetch_{fetch}_data_'
    if repeat:
        if fetch == 'uncached':
            return [prefix + 'repeat']
        return [grouped + 'repeat', 'cached_repeat', f'cached_{op}_repeat']
    if data in ('hit', 'uncached'):
        return [prefix + data]
    if fetch != 'uncached':
        leaf = 'dirty' if data == 'dirty' else 'no_writeback'
        return [grouped + 'replacements', 'cached_replacements', f'cached_{op}_{leaf}']
    if data == 'dirty':
        return [grouped + 'dirty_miss', prefix + 'dirty_miss']
    return [prefix + 'no_writeback', prefix + ('clean_miss' if data == 'clean' else 'invalid')]


def fixtures(op, fetch, data, repeat):
    if op in IMM:
        return ['immediate.rt', 'immediate.py']
    if repeat:
        return ['repeat_paths.rt', 'repeat_boundaries.rt']
    if data == 'uncached':
        return ['src/main.rt']
    if data == 'hit':
        return ['src/main.rt', 'repeat_hits.rt']
    if fetch != 'uncached':
        files = ['cached.rt']
    elif data == 'invalid':
        files = ['invalid.rt']
    else:
        suffix = 'store' if op == 'sw' else ('miss' if data == 'clean' else 'load')
        files = [f'{data}_{suffix}.rt']
    return files if data == 'dirty' else files + ['repeat_hits.rt']


def row(group, op, fetch='uncached', data='none'):
    repeat = group == 'repeat'
    off = data == 'dirty' or (data == 'uncached' and op == 'sw')
    return dict(id=f'{group}.{op}.{fetch}.{data}', opcode=IMM.get(op, 35 if op == 'lw' else 43),
                clause_path=clauses(op, fetch, data, repeat),
                entry_repeat='armed' if repeat else ('clear' if off else 'either'),
                claims=fields(op, fetch, data, repeat),
                fixture_sources=fixtures(op, fetch, data, repeat), runtime='unrun_by_inventory')


def matrix():
    return {
        'base': [row('base', *args) for args in product(('lw', 'sw'), FETCH, DATA)],
        'repeat': [row('repeat', op, f, 'dirty') for op, f in product(('lw', 'sw'), FETCH)],
        'imm6': [row('imm6', op) for op in IMM],
    }


def locations(rows, lib, spec):
    header = lib.split('pub fn step(&mut self)', 1)[1].split('\n    {', 1)[0]
    bound = re.findall(r'ensures\s*\{\s*(step_\w+) self.old self.new\s*\}', header)
    expected = {r['clause_path'][0] for r in rows}
    if len(expected) != 22 or Counter(bound) != Counter(sorted(expected)):
        raise ValueError('N64::step binding inventory changed')
    defs = {m[1]: spec.count('\n', 0, m.start()) + 1 for m in
            re.finditer(r'^(?:abbrev|unfoldable) pub (\w+) :', spec, re.M)}
    names = {name for r in rows for name in r['clause_path']}
    names.update('gpr_is effective word_at store_word sign_word line_index fetch_index hit_mask '
                 'replacement_frame filled_instruction dirty_replacement repeat_fill repeat_allocation'.split())
    return {name: defs[name] for name in sorted(names)}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def packet():
    groups = matrix()
    rows = sum(groups.values(), [])
    paths = set(PINS) | {'docs/spec/toplevel.md', 'docs/spec/reference-review.md',
                         'tools/verify_cleanroom/cache_mutations.py', 'tools/verify_cleanroom/replay_core.py',
                         'tools/reference_review/packet.py', 'tools/reference_review/src/main.rt',
                         'tools/reference_review/Rattle.json', 'tools/reference_review/twins.txt',
                         'tools/reference_review/test_packet.py', 'tools/verify_cleanroom/audit_proofs.py',
                         'tools/verify_cleanroom/proof_jobs.py', 'tools/verify_cleanroom/check_recorded.py',
                         'tools/lw_sw_witness/Rattle.json', 'tools/lw_sw_witness/repeat_boundaries.md',
                         '_bmad-output/initiative-rattlen64-full-completion/release-ledger.md',
                         'crates/n64/src/cop0_ops.rt', 'crates/n64/src/cop0_hazards.rt',
                         'crates/rsp/src/lib.rt'}
    paths.update('tools/lw_sw_witness/' + f for r in rows for f in r['fixture_sources'])
    hashes = {p: digest(ROOT / p) for p in sorted(paths)}
    for path, pin in PINS.items():
        if hashes[path] != pin:
            raise ValueError(f'remap coverage before changing pin for {path}')
    if len(ALL) != 44:
        raise ValueError('cache control inventory changed')
    lines = locations(rows, (ROOT / 'crates/n64/src/lib.rt').read_text(),
                      (ROOT / 'crates/n64/specs/Lib.antt').read_text())
    return dict(scope='untimed source inventory', disposition='blocked',
                unmet=['human MIPS III review', 'independent Reference, Rel, Next',
                       'complete device and COP0 transitions', 'bookkeeping noninterference',
                       'source-matched proof and witness replays'],
                crates_sha256=tree_digest(ROOT / 'crates'), inputs_sha256=hashes,
                cache_controls_required=sorted(ALL), spec_lines=lines, cases=groups)


def encode(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()


def verify(raw, current):
    if raw != encode(current):
        raise ValueError('review inventory differs from canonical current sources or format')


def twins(raw):
    """Strict model regression observation. Never accept cycle erasure on divergence."""
    lines = raw.decode('ascii').split('\n')
    if len(lines) != 9 or lines.pop() != '':
        raise ValueError('expected eight complete twin observations')
    pairs = []
    for store, valid in product(('false', 'true'), repeat=2):
        values = []
        for cycle in (20, 21):
            prefix = f'{store} {valid} {cycle} true true true '
            line = lines[len(pairs) * 2 + cycle - 20]
            expected = 17 if valid == 'true' and cycle == 20 else 34
            if line != prefix + str(expected):
                raise ValueError(f'unexpected twin observation for {prefix}')
            values.append(int(line.split()[-1]))
        pairs.append(dict(op='sw' if store == 'true' else 'lw', valid=valid == 'true',
                          gpr10=values, equal=values[0] == values[1]))
    return dict(scope='synthetic, reachability unknown', pairs=pairs,
                cycle_erasure='failed' if any(not x['equal'] for x in pairs) else 'unresolved',
                stdout_sha256=sha256(raw).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    choices = parser.add_mutually_exclusive_group()
    choices.add_argument('--check', type=Path)
    choices.add_argument('--twins', type=Path)
    args = parser.parse_args()
    if args.twins:
        result = twins(args.twins.read_bytes())
        sys.stdout.buffer.write(encode(result))
        return 1 if result['cycle_erasure'] == 'failed' else 0
    current = packet()
    if args.check:
        verify(args.check.read_bytes(), current)
        print('Inventory matches. Human review and proof obligations remain open.')
    else:
        sys.stdout.buffer.write(encode(current))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        print(f'invalid review input: {error}', file=sys.stderr)
        sys.exit(2)
