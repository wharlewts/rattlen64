"""Check first-read predictions and each separate equality claim."""
from collections import Counter
import json

from sp_flip import PIN,KEYS,PLAN,RESULT,FROZEN,PATCH,digest,old,require
from sp_polarity import schedule
from sp_flip_steps import report_steps
from sp_polarity_plan import bit,phase


def verify(pair,key):
    a,b = pair
    _,p,_,gap,action,_,_ = key
    require(not a["marker"],"unexpected override")
    step,cycles,tick,count,setup,command = b["marker"]
    require(tick==cycles*6+p and 0<=count<2**32 and
            (setup,command)==((16,8) if action==2 else (8,16)),"wrong command intervention")
    for flip,r in enumerate((a,b)):
        s,c,t,v = r["first"]
        require(0<step<s<r["steps"]<=50000000 and 0<r["primer"]<=50000000 and
                t==6*c+p and c>cycles and 0<=v<2**32,"clock mismatch")
        require(len(r["reference"])==7 and len(r["trace"])==64 and
                len(r["issue"])==120 and set(r["issue"])<=set("036"),"scope")
        order = schedule(gap,action)
        order[0] = gap,5-action if flip else action
        computed = "".join(str(bit(int(q),g,op)) for q,(g,op) in zip(r["issue"],order,strict=True))
        require(computed==r["bits"] and t%9==int(r["issue"][0]),"wrong deadline or sampled bit")


def score(doc):
    plan = old.read(PLAN,PIN)
    require(doc["plan"]==PIN and plan["parent"]==FROZEN and digest(PATCH.read_bytes())==plan["patch"],
            "plan identity")
    misses,steps,diagnostic = Counter(),Counter(),Counter()
    for pair,key,target in zip(doc["pairs"],KEYS,plan["targets"],strict=True):
        verify(pair,key)
        a,b = pair
        if [int(a["issue"][0]),int(a["bits"][0]),int(b["bits"][0])]!=target:
            misses["target"] += 1
        if any(phase(r["reference"])!=key[1] for r in pair):
            misses["phase"] += 1
        for k in ("primer","reference","steps","issue","first"):
            if a[k]!=b[k]:
                misses[k] += 1
        if a["bits"][1:]!=b["bits"][1:]:
            misses["later_bits"] += 1
        delta = b["steps"]-a["steps"]
        steps[delta] += 1
        diagnostic["clock_difference"] += a["timeline"]!=b["timeline"] or a["last"]!=b["last"]
        diagnostic["unexplained_steps"] += delta!=report_steps(key,b,True)-report_steps(key,a,False)
    return dict(pairs=len(KEYS),misses=misses,step_range=[min(steps),max(steps)],posthoc=diagnostic)


if __name__=="__main__":
    print(json.dumps(score(old.read(RESULT)),indent=2))
