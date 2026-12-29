"""Predict the effect of changing one discarded primer expected-detail word."""
from pathlib import Path
import json

from sp_flip import KEYS
from sp_flip_plan import RESULT as PRIOR
from sp_polarity import ROOT,digest,old,require
from sp_flip_steps import xor_steps
from sp_polarity import ref,context,ACTIONS,schedule

PLAN = ROOT/"sp-detail-plan.json"
RESULT = ROOT/"sp-detail-results.json"
PATCH = ROOT.parent.parent/"tools/timing_candidate/sp-detail.patch"


def cost(key,bits,change):
    """Use only the unmodified cold samples. The cold reference slots are zero."""
    _,_,_,gap,action,silent,_ = key
    token = old.token(22)
    hi,lo = token>>32,token&0xffffffff
    (header,first,_),expected = ref.layout(0)
    words = [expected[header,0]]+[0]*7
    for (_,op),bit in zip(schedule(gap,action),bits,strict=True):
        words.append((context(*ACTIONS[op])&~1024)|(int(bit)<<10))
    total = 0
    body = []
    for n,((case,column),detail) in enumerate(expected.items(),1):
        if change and (case,column)==(first,0):
            detail ^= 1024
        body.extend((n,case,column,0,0,0,words[n-1],detail,hi,lo))
        if n==128 or (n==48 and not silent):
            head = [0x4e363450,1,56+40*n,hi,lo,0,8388608,n,0,n+1,int(n==48),0]
            total += xor_steps(head+body+[0x454e4421])
    return total


def freeze(runners,controls):
    original = old.read(PRIOR)
    targets = []
    for key,control,pair in zip(KEYS,controls,original["pairs"],strict=True):
        require(control["warm"]==pair[0],"passive observer changed execution")
        bits = control["cold"]["bits"]
        delta = cost(key,bits,True)-cost(key,bits,False)
        targets.append(control["warm"]["primer"]+delta)
    return dict(parent=digest(PRIOR.read_bytes()),observer=digest(PATCH.read_bytes()),
                runners={f"{q}-{p}":digest((runners/q/f"sp{p}").read_bytes())
                         for q in ("overlap","wait") for p in ref.PHASES},
                controls=controls,primer_steps=targets,
                invariant=["cold","warm.issue","warm.bits","inferred_origin"],
                changed_some=["reference","reference_deltas"])


if __name__=="__main__":
    import sys
    print(json.dumps(freeze(Path(sys.argv[1]),old.read(Path(sys.argv[2]))),separators=(",",":")))
