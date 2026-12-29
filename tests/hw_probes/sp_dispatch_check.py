"""Check whether relocating one or two guest NOPs preserves early predictions."""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

from sp_dispatch import (KEYS,PLAN,ROOT,VARIANTS,bits,carry,digest,hashes,images,
                         old,predict,ref,require,study,template)

PIN = "3e3cadb49154c0870268901b2808dc4aa19d7844d0114fe973246b3ce96e3861"
RESULT = ROOT/"sp-dispatch-results.json"


def run(root,paths,workers):
    plan = old.read(PLAN,PIN)
    require([digest(p.read_bytes()) for p in paths]==plan["runners"],"runners")
    runners = dict(zip(ref.PHASES,paths,strict=True))
    results = {}
    with ref.registered(carry.PADDED,carry.Checker,carry.COMMAND):
        arms = images(root)
        require(hashes(arms)==plan["images"],"images")
        with ThreadPoolExecutor(workers) as pool:
            for variant in VARIANTS:
                base = 8*int(variant[-1])
                def job(key):
                    return old.execute(key,arms[variant],runners,base,carry.PADDED)
                results[variant] = list(pool.map(job,KEYS))
    return dict(plan=PIN,results=results)


def packet(rows,variant):
    panel = dict(runs=rows,runners=study.templates()[0],source=study.SOURCE,plan=study.PLAN,
                 images=old.read(PLAN,PIN)["images"][variant])
    summary = study.score(panel,KEYS,True)
    require(not any(summary["gates"].values()),"observer disagreement")
    return summary


def compare(target,r,obs):
    actual = bits(obs)
    changed = lambda a,b:[i for i,(x,y) in enumerate(zip(a,b,strict=True)) if x!=y]
    return changed(target["issue"],r["issue"]),changed(target["bits"],actual)


def score(doc):
    plan = old.read(PLAN,PIN)
    require(doc["plan"]==PIN and plan["parent"]==digest(carry.PANEL.read_bytes())
            and plan["table"]==template() and plan["runners"]==study.templates()[0]
            and list(doc["results"])==list(VARIANTS),"invalid receipt")
    summaries = {}
    for variant,rows in doc["results"].items():
        summary = packet(rows,variant)
        wrong = Counter()
        movements = Counter()
        shifted = Counter()
        paired = Counter()
        original = doc["results"]["original"+variant[-1]]
        zero = doc["results"]["original0"]
        for key,r,base,other in zip(KEYS[::2],rows[::2],zero[::2],original[::2],strict=True):
            phase,panel,_,_,_ = key
            p,target = predict(r["raw"],panel,variant,plan["table"])
            require(p==phase,"misclassified signature")
            obs = old.restore(r,key)
            j,k = compare(target,r,obs)
            for trial in j:
                wrong[f"issue-{trial}"]+=1
            for trial in k:
                wrong[f"bit-{trial}"]+=1
            paired.update(trace=r["trace"]!=other["trace"],raw=r["raw"]!=other["raw"],
                          words=r["words"]!=other["words"],steps=r["steps"]!=other["steps"])
            z = old.restore(base,key)
            for i,(u,v,x,y) in enumerate(zip(bits(z),bits(obs),base["issue"],r["issue"],strict=True)):
                if u!=v:
                    gap,action = ref.schedule(panel)[i]
                    movements[f"bit-{study.NAMES[panel]}-{gap}-{action}-{phase}-{i}"]+=1
                if x!=y:
                    gap,action = ref.schedule(panel)[i]
                    if action>=2 and 17<=gap<=22:
                        shifted[study.NAMES[panel]]+=1
                    movements[f"residue-{phase}-{i}"]+=1
        summaries[variant] = dict(pairs=summary["pairs"],wrong=wrong,changes_vs_zero=movements,
                                  shifted_sp=shifted,vs_original=paired,conservative=summary["conservative"]["total"])
    return summaries


if __name__=="__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--run",type=Path,nargs=4,metavar=("BUNDLES","P0","P3","P6"))
    cli.add_argument("--workers",type=int,default=4)
    args = cli.parse_args()
    if args.run:
        report = run(args.run[0],[p.resolve() for p in args.run[1:]],args.workers)
        print(json.dumps(report,separators=(",",":")))
    else:
        print(json.dumps(score(old.read(RESULT)),indent=2))
