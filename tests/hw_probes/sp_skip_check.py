"""Score phase-6 first dispatch separately from later resident changes."""
from collections import Counter
import json
from sp_skip import COMBOS,PLAN,RESULT,SOURCE,SKIPS,POLICIES,FROZEN,targets,digest,require
from sp_polarity import ref,schedule,old
from sp_polarity_plan import bit,phase

PIN = "4dd37fac527ada1e6342fbe130b5353b356735e012bbb25293962700726afb68"
PROTOCOL = "bee8d7c520ec7202efbdc281376574b33d0f26174545f7f9bea54043be0dfc79"


def clocks(runs,policy):
    for key,r in zip(COMBOS,runs,strict=True):
        pad,gap,op,silent,status = key
        require(r["key"]==[policy,6,*key] and 0<r["steps"]<=50000000 and
                len(r["trace"])==64 and len(bytes.fromhex(r["trace"]))==32,"identity")
        raw = r["reference"]
        require(len(raw)==7 and all(type(w) is int and 0<=w<2**32 for w in raw),"reference")
        require(len(r["issue"])==120 and set(r["issue"])<=set("036"),"issue")
        calc = "".join(str(bit(int(x),g,a)) for x,(g,a) in zip(r["issue"],schedule(gap,op),strict=True))
        require(r["bits"]==calc,"deadline")
        if not status:
            clock = r
            require(max(raw[1::2])<2**24,"clock")
        else:
            require(len(set(raw[1::2]))==1 and raw[1]&~8==128 and raw[::2]==clock["reference"][::2]
                    and all(r[field]==clock[field] for field in ("trace","bits","issue")),"pair")
            yield (pad,gap,op,silent),clock


def score(doc):
    plan = old.read(PLAN,PIN)
    require(digest(PLAN.with_suffix(".md").read_bytes())==PROTOCOL and
            doc["plan"]==PIN and digest(SOURCE.read_bytes())==plan["source"]
            and plan["parent"]==FROZEN and plan["targets"]==targets() and
            doc["results"].keys()==plan["targets"].keys(),"scope")
    unknown = []
    cache = {}
    counts = Counter()
    summary = {}
    for n in SKIPS:
        comparison = Counter()
        for policy in POLICIES:
            label = f"{policy}/{n}"
            target = plan["targets"][label]
            for key,r in clocks(doc["results"][label],policy):
                pad,gap,op,silent = key
                cache[n,policy,key] = r
                counts["issue"] += int(r["issue"][0])!=target["issue"][pad]
                counts["bit"] += int(r["bits"][0])!=target["bits"][f"{gap}-{op}"][pad]
                raw = r["reference"]
                origin = phase(raw)
                counts["abstain"] += origin is None
                counts["wrong_origin"] += origin not in (None,6)
                if origin is None:
                    unknown.append([label,*key,ref.deltas(raw[::2],32),ref.deltas(raw[1::2],24)])
                if op==3:
                    ack = cache[n,policy,(pad,gap,2,silent)]
                    counts["polarity"] += ack["bits"][0]==r["bits"][0]
                if n==0:
                    control = cache[-1,policy,key]
                    for field in ("bits","issue","reference","trace"):
                        counts["sham_"+field] += r[field]!=control[field]
                if policy=="wait":
                    other = cache[n,"overlap",key]
                    differences = [i for i,(a,b) in enumerate(zip(r["bits"],other["bits"],strict=True))
                                   if a!=b]
                    comparison["changed_vectors"] += bool(differences)
                    comparison["changed_bits"] += len(differences)
                    comparison["first"] += 0 in differences
                    comparison[f"gap{gap}"] += 0 in differences
        summary[n] = comparison
    return dict(checks=counts,policy_differences=summary,unknown=unknown)


if __name__=="__main__":
    print(json.dumps(score(old.read(RESULT)),indent=2))
