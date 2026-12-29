"""Lock forecasts from prior overlap templates and separate wait-first controls."""
from collections import defaultdict
from itertools import product
import json
from sp_polarity import CALIBRATION,PLAN,PIN,digest,jobs,old,ref,require,schedule,study


def phase(raw):
    c,d = ref.deltas(raw[::2],32),ref.deltas(raw[1::2],24)
    candidates = study.maps(study.STAGES)[1].get((c,d),set())
    return next(iter(candidates)) if len(candidates)==1 else None


def bit(residue,gap,action):
    due = (6+(-(residue+6))%9)+(63 if action<2 else 108)
    return int(bool(action&1)==(due<=6*(gap+1)))


def pairs(doc,training):
    require(doc["ordinal"]==(20 if training else 21),"ordinal")
    for key,r in zip(jobs(training),doc["runs"],strict=True):
        require(r["key"]==list(key) and 0<r["steps"]<=50000000 and len(r["trace"])==64
                and len(bytes.fromhex(r["trace"]))==32,"run")
        require(len(r["issue"])==len(r["bits"])==120 and set(r["issue"])<=set("036")
                and set(r["bits"])<=set("01"),"incomplete trial")
        calc = "".join(str(bit(int(q),g,a)) for q,(g,a) in zip(r["issue"],schedule(*key[3:5]),strict=True))
        require(calc==r["bits"],"issue/bit conflict")
        raw = r["reference"]
        require(len(raw)==7 and all(type(v) is int and 0<=v<2**32 for v in raw),"reference")
        if not key[-1]:
            clock = r
            require(max(raw[1::2])<2**24,"clock width")
        else:
            require(len(set(raw[1::2]))==1 and raw[1]&~8==128 and raw[::2]==clock["reference"][::2]
                    and all(clock[k]==r[k] for k in ("issue","bits","trace")),"observer gates")
            yield key[:-1],clock


def freeze():
    controls = old.read(CALIBRATION)
    prior = old.read(PLAN,PIN)
    require(controls["runners"]["overlap"]==prior["runners"] and len(set(controls["images"]))==72,
            "scope")
    table = {}
    for (_,p,pad,_,_,silent),r in pairs(controls,True):
        key = f"{p}-{pad}"
        pair = [int(prior["table"][f"{pad}-{p}-0"]["issue"][0]),int(r["issue"][0])]
        require(table.setdefault(key,pair)==pair,"reporter dependence")
    forecasts = {}
    groups = defaultdict(list)
    for side,policy in enumerate(("overlap","wait")):
        for p in ref.PHASES:
            residues = [table[f"{p}-{pad}"][side] for pad in range(3)]
            samples = {f"{g}-{a}":[bit(q,g,a) for q in residues] for g,a in product((17,18,19),(2,3))}
            name = f"{policy}-{p}"
            forecasts[name] = dict(issue=residues,bits=samples)
            groups["".join(map(str,samples["18-2"]))].append(name)
    return dict(source=digest(CALIBRATION.read_bytes()),prior=PIN,ordinal=21,targets=forecasts,
                groups=groups,runners=controls["runners"],images=controls["images"])


if __name__=="__main__":
    print(json.dumps(freeze(),separators=(",",":")))
