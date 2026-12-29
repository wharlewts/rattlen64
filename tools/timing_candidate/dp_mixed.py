"""Check frozen fresh-slot and shared-credit schedules for command source changes."""
from argparse import ArgumentParser
from functools import cache
from pathlib import Path
import json

from dp_source import BASE, FIELDS, digest

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE/"dp_mixed.json"
PLAN = "43cd3f1ccebefade5520664ab247239a04163ddcdbb22bf9ab0b5ef6cda059a2"
CASES = range(48)
CHANGE = (0,0,23,24,25,26,27,23,24,25,0,0,0,0,27,28,29,30,31,28,110,111,112,113)
# Fixed before reading the trace. A tuple is (target type, completion edge).
SHARED = ("P27 C25 C25 C25 C27 C27 P27 P27 P27 C25 P27 C25 "
          "P31 C113 C113 C112 C113 C112 P31 P32 P114 P115 P115 C113").split()
FRESH = {3:"C26",5:"C28",8:"P28",15:"C113",17:"C113",22:"P116"}
START_COLOR = {1,7,8,9,11,13,19,20,21,22,23}


@cache
def events(row, fresh):
    label = FRESH.get(row,SHARED[row]) if fresh else SHARED[row]
    target = int(label[1:])
    prefix = [(27,69,"P"),(27,111,"P")] if row>=12 else []
    if label[0]=="C":
        return prefix+[(target,target,"C"),(target+2,target+44,"F")]
    first = max(target,111 if prefix else 0)+42
    return prefix+[(target,first,"P"),(target,first+42,"F")]


def divider(row, t, fresh):
    target,_,op = events(row,fresh)[-2]
    if t>=target:
        return int(op=="C" and t==target+1)
    if t<23:
        return t
    if row<12:
        reset = CHANGE[row] if fresh and row in (3,4,5,8) and t>=CHANGE[row] else 23
        return t-reset
    if t<27:
        return t-23
    if row in (12,18):
        return t-27
    if row in (19,20,21,22):
        start = CHANGE[row] if fresh else min(111,CHANGE[row])
        return max(t-start,0)
    credit = 0
    if row in (15,16,17) and (not fresh or t<CHANGE[row]):
        credit = min(t,CHANGE[row])-27
    return credit+max(0,t-111)


def expected(case, t, fresh):
    row, initial = divmod(case,2)
    xbus = initial ^ int(0<CHANGE[row]<=t)
    color = 0x55667788 if initial==(row in START_COLOR) else 0x11223344
    commands = events(row,fresh)
    queue = [(r,op) for a,r,op in commands if a<=t<r]
    retired = [op for a,r,op in commands if r<=t]
    count = len(retired)+len(queue)
    full = retired.count("F")
    active = t<commands[-1][1]
    dma = count<len(commands)
    cmd = active and t>=23
    flags = xbus + 8*active + 32*active + 64*cmd + 128*(not active) + 256*dma
    bits = sum((op=="F")<<i for i,(_,op) in enumerate(queue))
    age = 42-(queue[0][0]-t) if queue else 0
    return (BASE,BASE+8*len(commands),BASE+8*count,flags,(0xfffff0+t)&0xffffff,
            int(cmd),int(active),0,8+32*full,full,retired.count("P"),full,len(retired),
            len(queue),age,bits,color if "C" in retired else 0,0,divider(row,t,fresh),1,0)


def prediction(fresh):
    for case in CASES:
        for t in range(301):
            yield " ".join(map(str,("dp",case,t,*expected(case,t,fresh))))


def compare(actual, fresh):
    results = []
    for line,want in zip(actual,prediction(fresh),strict=True):
        data, reference = line.split(),want.split()
        if (data[:3]!=reference[:3] or len(data)!=len(reference)
                or not all(v.isascii() and v.isdigit() for v in data[3:])):
            raise ValueError("bad trace row")
        case,t = map(int,data[1:3])
        if not t:
            result = dict(case=case,bad=0,mmio=0,first={})
            results.append(result)
        bad = [i for i,(a,b) in enumerate(zip(data[3:],reference[3:])) if a!=b]
        result["bad"] += bool(bad)
        result["mmio"] += any(i<9 for i in bad)
        for i in bad:
            result["first"].setdefault(FIELDS[i],[t,int(reference[3+i]),int(data[3+i])])
    return results


def build(raw):
    lines = raw.decode("ascii").splitlines()
    plan = digest((HERE/"dp_mixed-plan.md").read_bytes())
    if plan!=PLAN:
        raise ValueError("changed predictions")
    witness = digest((HERE/"dp_mixed"/"src"/"main.rt").read_bytes())
    return dict(witness=witness,plan=plan,trace=digest(raw),
                shared=compare(lines,False),fresh=compare(lines,True))


def score(doc):
    reference = build(("\n".join(prediction(False))+"\n").encode())
    if reference!=doc:
        raise ValueError("different trace or unresolved model fields, inspect case report")
    return {policy:dict(cases=len(CASES),samples=301*len(CASES),
                        disagreements=sum(bool(r["bad"]) for r in doc[policy]),
                        mmio_cases=sum(bool(r["mmio"]) for r in doc[policy]),
                        bad=sum(r["bad"] for r in doc[policy]),
                        mmio=sum(r["mmio"] for r in doc[policy])) for policy in ("shared","fresh")}


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--build",type=Path)
    args = parser.parse_args()
    out = build(args.build.read_bytes()) if args.build else score(json.loads(ARCHIVE.read_bytes()))
    print(json.dumps(out,separators=(",",":")))
