"""Inventory explicit contract obligations and run independent, isolated proof jobs."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from audit_proofs import CRATES, audit_static_hygiene, scan_functions, strip_rust_comments_and_strings
from replay_core import tree_digest

ROOT = Path(__file__).resolve().parents[2] / "crates"


def inventory(root):
    """One row per declaration. Clauses measure annotation, not semantic strength."""
    rows = []
    for crate in CRATES:
        for path in sorted((root / crate / 'src').rglob('*.rt')):
            source = strip_rust_comments_and_strings(path.read_text())
            lines = source.splitlines()
            for fn in scan_functions(source):
                start = fn['start_line']
                stop = fn['end_line'] - fn['body_lines'] + 1
                header = '\n'.join(lines[start-1:stop])
                clauses = [len(re.findall(r'\b'+key+r'\b',header))
                           for key in ('requires','ensures')]
                rows.append((crate,str(path.relative_to(root)),start,fn['name'],*clauses))
    return rows


def write_inventory(root, out):
    rows = inventory(root)
    hygiene = audit_static_hygiene(root)
    observed = len(rows),sum(r[4] for r in rows),sum(r[5] for r in rows)
    expected = tuple(hygiene['total_'+key] for key in ('fns','requires','ensures'))
    if observed != expected or not hygiene['passed']:
        raise ValueError(f'Inventory {observed} vs audit {expected}, '
                         f'{hygiene["hygiene_violations"]} hygiene violations')
    with (out/'functions.csv').open('x') as stream:
        writer = csv.writer(stream,lineterminator='\n')
        writer.writerow(('crate','path','line','function','requires','ensures'))
        writer.writerows(rows)
    return dict(tree=tree_digest(root),functions=len(rows),postconditions=observed[2],
                annotated=sum(r[5]>0 for r in rows))


def run_job(root, out, crate, timeout, threads):
    if crate not in CRATES:
        raise ValueError('unknown crate')
    log = out/(crate+'.log')
    with tempfile.TemporaryDirectory(prefix='rattle-job-') as work:
        work = Path(work)
        copy = work/'crates'
        shutil.copytree(root,copy,ignore=shutil.ignore_patterns('target'))
        env = dict(os.environ,ANTT_CACHE_DIR=str(work/'cache'))
        env.pop('CARGO_TARGET_DIR',None)
        try:
            with log.open('xb') as stream:
                cmd = ['cargo-rattle','prove','--no-cache','-j',str(threads)]
                p = subprocess.run(cmd,cwd=copy/crate,stdout=stream,stderr=subprocess.STDOUT,
                                   env=env,timeout=timeout)
            code = p.returncode
        except subprocess.TimeoutExpired:
            return dict(crate=crate,status='timeout')
    messages = log.read_text(errors='replace').splitlines()
    errors = [s[:400] for s in messages if s.startswith('error:')]
    proved = any(s.lstrip().startswith('Proved ') and f'`rattlen64_{crate}`' in s for s in messages)
    return dict(crate=crate,status='candidate' if code==0 and proved and not errors else 'failed',
                exit=code,diagnostics=errors[:12])


def batch(root, out, names, workers, threads, timeout):
    if len(set(names)) != len(names) or not set(names).issubset(CRATES):
        raise ValueError('duplicate or unknown job')
    if min(workers,threads,timeout)<1:
        raise ValueError('invalid resource limit')
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix='rattle-input-') as work:
        snapshot = Path(work)/'crates'
        shutil.copytree(root,snapshot,ignore=shutil.ignore_patterns('target'))
        report = write_inventory(snapshot,out)
        with ThreadPoolExecutor(workers) as pool:
            report['jobs'] = list(pool.map(
                lambda c: run_job(snapshot,out,c,timeout,threads),names))
    report['release_certified'] = False
    (out/'jobs.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('out',type=Path)
    ap.add_argument('--crate',choices=CRATES,action='append',default=[])
    ap.add_argument('--workers',type=int,default=2)
    ap.add_argument('--threads',type=int,default=2)
    ap.add_argument('--timeout',type=int,default=1800)
    a = ap.parse_args()
    result = batch(ROOT,a.out,a.crate,a.workers,a.threads,a.timeout)
    print(json.dumps(result,indent=2))
    raise SystemExit(int(any(j['status']!='candidate' for j in result['jobs'])))
