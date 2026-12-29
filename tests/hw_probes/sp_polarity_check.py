"""Compare held first-read predictions. Retain all collisions across policies."""
from collections import Counter,defaultdict
import json
from sp_polarity import ref,HELD,FORECAST,old,require
from sp_polarity_plan import freeze,pairs,phase

FROZEN = "0dc5840299073356e384da5f11f7d67999c97045b98ef70bbb22b0ac8cab905d"


def verify_plan():
    plan = old.read(FORECAST,FROZEN)
    require(plan==freeze(),"changed prediction")
    return plan


def score(doc):
    plan = verify_plan()
    require(all(plan[k]==doc[k] for k in ("ordinal","images","runners")),"scope")
    errors,transfer = Counter(),Counter()
    signatures = defaultdict(dict)
    reference,complete = Counter(),Counter()
    overlap = {}
    comparison = {}
    matched = Counter()
    for (policy,p,pad,gap,op,silent),r in pairs(doc,False):
        label = f"{policy}-{p}"
        target = plan["targets"][label]
        residue = target["issue"][pad]
        expected = target["bits"][f"{gap}-{op}"][pad]
        if policy=="overlap":
            overlap[p,pad,gap,op,silent] = r["bits"]
        elif overlap[p,pad,gap,op,silent]==r["bits"]:
            complete[p] += 1
        if phase(r["reference"])!=p:
            errors["origin"] += 1
        if int(r["issue"][0])!=residue:
            errors["issue"] += 1
        if int(r["bits"][0])!=expected:
            errors["bit"] += 1
        for j in (40,80):
            if int(r["issue"][j])!=residue:
                transfer[f"issue-{j}"] += 1
            if int(r["bits"][j])!=expected:
                transfer[f"bit-{gap}-{j}"] += 1
        key = label,pad,gap,silent
        if op==2:
            comparison[key] = r
            if gap==18:
                signatures[label,silent][pad] = r["bits"][0]
        else:
            other = comparison[key]
            for j in (0,40,80):
                if r["bits"][j]==other["bits"][j]:
                    errors[f"polarity-{j}"] += 1
            if r["issue"]!=other["issue"]:
                errors["polarity-issue-sequence"] += 1
            if r["reference"]!=other["reference"]:
                reference["words"] += 1
            for j,label,width in ((0,"count",32),(1,"clock",24)):
                x,y = r["reference"][j::2],other["reference"][j::2]
                reference[label] += x!=y
                reference[label+"-deltas"] += ref.deltas(x,width)!=ref.deltas(y,width)
            matched[gap] += 1
    groups = defaultdict(list)
    for (label,silent),entries in signatures.items():
        groups["".join(entries[i] for i in range(3))].append([label,silent])
    return dict(reference_differences=reference,identical_policy_bits=complete,errors=errors,transfer=transfer,patterns=groups,paired=matched)


if __name__=="__main__":
    print(json.dumps(score(old.read(HELD)),indent=2))
