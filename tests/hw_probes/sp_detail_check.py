"""Measure whether discarded reporting work carries into the warm SP workload."""
from collections import Counter
import json

from sp_detail_plan import KEYS,PRIOR,PLAN,RESULT,PATCH,cost,digest,old,ref,require
from sp_polarity_plan import bit,phase,schedule

PIN = "6f154ce9d5664479509b6f9f5cca86dd25c71e3d641916377f45a8ca275ce2bc"


def validate(record,key):
    warm,cold = record["warm"],record["cold"]
    steps,cycles,tick,count = record["end"]
    require(steps==warm["primer"] and 0<steps<=50000000 and tick==6*cycles+key[1]
            and 0<=count<2**32 and 0<warm["steps"]<=50000000,"clocks")
    require(cold["call"][0]==(0x800023f8 if key[5] else 0x80002ed8) and
            len(cold["bits"])==120 and set(cold["bits"])<=set("01"),"primer")
    require(len(warm["reference"])==7 and len(warm["issue"])==120
            and set(warm["issue"])<=set("036"),"warm samples")
    bits = "".join(str(bit(int(q),g,a)) for q,(g,a) in
                   zip(warm["issue"],schedule(*key[3:5]),strict=True))
    require(bits==warm["bits"],"sample mismatch")


def score(result):
    plan = old.read(PLAN,PIN)
    require(plan["parent"]==digest(PRIOR.read_bytes()) and plan["observer"]==digest(PATCH.read_bytes()),
            "training input or observer changed")
    baselines = old.read(PRIOR)["pairs"]
    counts = Counter()
    deltas = []
    for key,base,actual,predicted,previous in zip(KEYS,plan["controls"],result,
                                                  plan["primer_steps"],baselines,strict=True):
        validate(base,key)
        validate(actual,key)
        require(base["warm"]==previous[0] and base["cold"]==actual["cold"],"observer or cold changed")
        before,after = base["warm"],actual["warm"]
        bits = base["cold"]["bits"]
        delta = cost(key,bits,True)-cost(key,bits,False)
        require(predicted==before["primer"]+delta,"forecast changed")
        x,y = before["reference"],after["reference"]
        dc = ref.deltas(x[::2],32)!=ref.deltas(y[::2],32)
        dd = ref.deltas(x[1::2],24)!=ref.deltas(y[1::2],24)
        counts["different_change_sets"] += (base["end"][1]!=actual["end"][1])!=(x!=y)
        counts["first_cycle"] += before["first"][1]!=after["first"][1]
        counts["first_count"] += before["first"][3]!=after["first"][3]
        counts.update(wrong_steps=predicted!=after["primer"],primer_steps=before["primer"]!=after["primer"],
                      primer_cycles=base["end"][1]!=actual["end"][1],reference=x!=y,
                      count_deltas=dc,clock_deltas=dd,either_delta=dc or dd,
                      origin_failure=phase(y)!=key[1],issue=before["issue"]!=after["issue"],
                      bits=before["bits"]!=after["bits"],first=before["first"]!=after["first"],
                      timeline=before["timeline"]!=after["timeline"])
        deltas.append(after["primer"]-before["primer"])
    return dict(pairs=len(KEYS),differences=counts,range=[min(deltas),max(deltas)])


if __name__=="__main__":
    print(json.dumps(score(old.read(RESULT)),indent=2))
