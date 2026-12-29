"""Observe the five unclassified references and three controls for each."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import subprocess
import tempfile

from sp_skip import COMBOS,PLAN,RESULT,SKIPS,displaced,change,carry,ref,digest,require
from sp_skip_check import PIN,score,old
from sp_polarity import inspect

PATCH = PLAN.parent.parent.parent/"tools/timing_candidate/sp-reference.patch"
REPORT = PLAN.with_name("sp-reference-results.json")


def selected(panel):
    missing = score(panel)["unknown"]
    require(len(missing)==5,"unexpected abstentions")
    for label,pad,gap,act,silent,_,_ in missing:
        require(not silent and label in ("overlap/1","overlap/2"),"scope")
        for name,arm,quiet in (("abstention",label,False),("policy",label.replace("overlap","wait"),False),
                               ("silent",label,True),("branch","overlap/0",False)):
            for status in (False,True):
                i = COMBOS.index((pad,gap,act,quiet,status))
                yield name,arm,i


def replay(runner,image,parent):
    policy,p,pad,gap,action,silent,status = parent["key"]
    token = old.token(23)
    with tempfile.TemporaryDirectory() as folder:
        cart = Path(folder)/"boot.z64"
        with cart.open("wb") as f:
            f.write(image)
            f.seek(0x03f00fc0)
            f.write(token.to_bytes(8,"big"))
        proc = subprocess.run([runner.resolve(),cart,"50000000","--pipeline"],
                              capture_output=True,check=True,timeout=120)
    pos = proc.stderr.index(b"SPQ ")
    steps,rows = old.decode_candidate(carry.PADDED[pad*8+status],token,proc.stdout,silent)
    result = inspect(proc.stderr[pos:],{r[1:3]:r[6] for r in rows},p,gap,action,steps)
    require(dict(key=parent["key"],**result)==parent,"passive observer changed results")
    lines = proc.stderr[:pos].splitlines()
    require(len(lines)==23 and all(line.startswith(b"SPREF ") for line in lines),"observer trace")
    return [list(map(int,r.split()[1:])) for r in lines]


def build(inputs,paths):
    panel = old.read(RESULT)
    plan = old.read(PLAN,PIN)
    runners = dict(zip(("overlap","wait"),paths,strict=True))
    jobs = list(selected(panel))
    with ref.registered(carry.PADDED,carry.Checker,carry.COMMAND):
        original = ref.images(inputs,carry.PADDED,carry.matched)
        def run(job):
            name,label,i = job
            policy,n = label.split("/")
            pad,gap,action,silent,status = COMBOS[i]
            image = displaced(change(original[8*pad+status,silent],gap,action),int(n))
            require(digest(image)==plan["images"][i][SKIPS.index(int(n))],"wrong image")
            return replay(runners[policy],image,panel["results"][label][i])
        with ThreadPoolExecutor(5) as pool:
            rows = list(pool.map(run,jobs))
    return dict(parent=digest(RESULT.read_bytes()),patch=digest(PATCH.read_bytes()),
                runners={k:digest(v.read_bytes()) for k,v in runners.items()},rows=rows)


if __name__=="__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("inputs",type=Path)
    cli.add_argument("runners",type=Path,nargs=2)
    args = cli.parse_args()
    print(json.dumps(build(args.inputs,args.runners),separators=(",",":")))
