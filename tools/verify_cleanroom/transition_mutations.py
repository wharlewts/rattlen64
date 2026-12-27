"""Additional targeted negative controls for the console transition and numeric contracts."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from audit_proofs import classify_mutant_refusal
from proof_jobs import ROOT, run_job, tree_digest

# Each diagnostic must name the expected function in the failing crate.
CASES = [
    ('vr4300', 'lib', 'raise_exception',
     'self.cop0[cop0::COP0_EPC] = cur_pc.wrapping_sub(4);',
     'self.cop0[cop0::COP0_EPC] = cur_pc;'),
    ('rcp_dma', 'vi', 'vi_advance_line',
     '(bus.vi.v_intr & 0x03FE);', '(bus.vi.v_intr & 0x03FF);'),
    ('rcp_dma', 'sp', 'sp_dma_sp_to_rdram',
     '        fp_start = hull.start;\n', ''),
    ('bits', 'lib', 'f32_cmp_eq',
     'else if f32_is_zero(a) && f32_is_zero(b) {\n        true',
     'else if f32_is_zero(a) && f32_is_zero(b) {\n        a == b'),
    ('rsp', 'valu', 'exec_vsar', '8 => rsp.acc_hi,', '8 => rsp.acc_lo,'),
    ('n64', 'cop0_hazards', 'sample_interrupt',
     '    crate::sync_mi_irq(&mut n64.cop0, &n64.bus.mi);\n', ''),
    ('n64', 'mem', 'sync_after_sp_dma',
     '        n64.rsp.next_pc = next_pc;', '        n64.rsp.next_pc = pc;'),
    ('n64', 'lib', 'try_interrupt',
     '    tick_timers(n64);\n    n64.cpu.gpr[0] = 0;','    n64.cpu.gpr[0] = 0;'),
    ('cop0_tlb', 'exception', 'eret',
     '        cop0.status &= !STATUS_ERL;', '        cop0.status &= !STATUS_EXL;'),
    ('bits', 'lib', 'f32_sqrt_ex',
     'let sticky = if r_fin != 0', 'let sticky = if r_fin == 0'),
    ('bits', 'f64', 'f64_sqrt_ex',
     'sqrt_step55(m_adj << 10)', 'sqrt_step55(m_adj << 9)'),
    ('bits', 'lib', 'f32_div_ex',
     'let num = ma_adj << 25;', 'let num = ma_adj << 24;'),
]


def mutate(root, case):
    crate, module, _, original, replacement = case
    path = root/crate/'src'/(module+'.rt')
    src = path.read_text()
    if src.count(original) != 1:
        raise ValueError(f'nonunique mutation anchor in {path}')
    path.write_text(src.replace(original, replacement))


def vi_refusal(log):
    # The VI comparison has two explicit AnTT proofs. Require failures
    # at those exact source locations, plus the containing crate verdict.
    proof = (ROOT/'rcp_dma/proofs/Lib.antt').read_text().splitlines()
    errors = [s for s in log.splitlines() if s.startswith("error:")]
    if len(errors) != 3 or errors[-1] != "error: the theorem of `rattlen64_rcp_dma` failed, so nothing is proved":
        return False
    if not all(s.endswith("`grind` found no proof.") for s in errors[:2]):
        return False
    for clause in (4, 5):
        start = f"vi-vi_advance_line-returns-clause-unnamed-{clause} known ="
        line = proof.index(start) + 2
        if f"--> proofs/Lib.antt:{line}:5" not in log or proof[line-1] not in log:
            return False
    return log.count("the goal fails, where it asks for") == 2


def check(out):
    out.mkdir()
    report = dict(tree=tree_digest(ROOT), cases=[])
    for i, case in enumerate(CASES, 47):
        crate, _, function, *_ = case
        dest = out/str(i)
        dest.mkdir()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/'crates'
            shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns('target'))
            if tree_digest(root) != report['tree']:
                raise ValueError('crate sources changed during mutation checks')
            mutate(root, case)
            job = run_job(root, dest, crate, 1800, 4)
        log = (dest/(crate+'.log')).read_text(errors='replace')
        killed, _, messages = classify_mutant_refusal(job.get('exit', -1), log, crate)
        passed = job.get('exit') == 101 and killed and any(function in s for s in messages)
        if i == 48:
            passed = job.get('exit') == 101 and vi_refusal(log)
        row = dict(crate=crate, function=function, rejected=passed)
        if i <= 52:
            row['window'] = i
        else:
            row['control'] = f'T{i}'
        print(json.dumps(row), flush=True)
        report['cases'].append(row)
    (out/'results.json').write_text(json.dumps(report, indent=2)+'\n')
    return all(row['rejected'] for row in report['cases'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    raise SystemExit(int(not check(parser.parse_args().out)))
