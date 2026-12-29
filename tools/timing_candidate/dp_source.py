"""Independent schedules and source policies for the synthetic DP source witness."""
from argparse import ArgumentParser
from collections import Counter
from functools import cache
from hashlib import sha256
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
SOURCE = HERE/"dp_source"/"src"/"main.rt"
ARCHIVE = HERE/"dp_source.json"
PLAN = "3dade18ceb2338ba101e27fd946c6d37a90e0f28564916bf5f9a128ee06c3ed6"
FIELDS = ("start end current status clock bufbusy pipebusy tmem mi dp_sync pipe full "
          "commands depth age bits color rects divider mirrors pending").split()
BASE = 0x1ff8
CHANGES = ((), (11,), *((i,) for i in range(23,35)), (41,), (68,), (69,), (25,26), (28,),
           (), (80,), (111,), (112,), (114,), (115,), (153,), (154,), (155,), (156,))
POLICIES = ("admit","submit","begin","word","retire")
CASES = range(2*len(CHANGES))


def length(case):
    return 5 if case//2 < 19 else 29


def source(case, t):
    """Source immediately after the specified edge and any CPU write."""
    return (case + sum(v <= t for v in CHANGES[case//2])) % 2


def wall(case, active):
    return active + 7*int(case//2==18 and active>25)


@cache
def schedule(case, policy="admit"):
    # Up to pair 13 the consumer cannot stall fetch. At capacity the second
    # retirement on edge 111 opens two slots. Edge 153 opens one more.
    arrivals = [27,27,31,31,33] if length(case)==5 else [
        *[27+4*(i//2) for i in range(26)],115,115,155]
    events = []
    for j, admit in enumerate(arrivals):
        tail = j==len(arrivals)-1
        start = admit-(1 if tail else 3)
        word = admit if tail or j%2 else admit-2
        retire = 69+42*j
        use = dict(admit=admit, submit=0, begin=start, word=word, retire=retire)[policy]
        # Post-edge writes cannot change the source of the edge just sampled.
        xbus = source(case,wall(case,use)-1)
        op = "F" if (j+xbus)%2 else "P"
        events.append((admit,retire,op,start))
    return events


def expected(case, t):
    frozen = case//2==18 and 25<=t<32
    u = t-min(7,max(0,t-25)) if case//2==18 else t
    events = schedule(case)
    queue = [(r,op) for a,r,op,_ in events if a<=u<r]
    retired = [op for a,r,op,_ in events if r<=u]
    count = len(retired)+len(queue)
    full = retired.count("F")
    irq = any(r==u and op=="F" for _,r,op,_ in events)
    active = len(retired)<len(events)
    dma = count<len(events)
    cmd = active and u>=23
    flags = (source(case,t) + 2*frozen + 8*(not full) + 32*active + 64*cmd
             + 128*(not active) + 256*dma)
    bits = sum((op=="F")<<i for i,(_,op) in enumerate(queue))
    age = 42-(queue[0][0]-u) if queue else 0
    divider = u if u<23 else 0
    if dma and u>=23:
        divider = max(0,u-events[count][3]+1)
    return (BASE,BASE+8*len(events),BASE+8*count,flags,(0xfffff0+t)&0xffffff,
            int(cmd and not full),int(active and not full),0,8+32*irq,full,
            len(retired)-full,full,len(retired),len(queue),age,bits,0,0,divider,1,0)


def ticks():
    for case in CASES:
        for t in range(length(case)*42+151):
            yield case,t


def prediction():
    for case,t in ticks():
        yield " ".join(map(str,("dp",case,t,*expected(case,t))))


def digest(blob):
    return sha256(blob).hexdigest()


def inventory():
    plan = digest((HERE/"dp_source-plan.md").read_bytes())
    if plan!=PLAN:
        raise ValueError("changed schedule")
    return dict(plan=plan,witness=digest(SOURCE.read_bytes()))


def evaluate(lines):
    result = []
    for (case,t),line in zip(ticks(),lines,strict=True):
        fields = line.split()
        if (fields[:3]!=["dp",str(case),str(t)] or len(fields)!=3+len(FIELDS)
                or not all(w.isascii() and w.isdigit() for w in fields[3:])):
            raise ValueError("malformed or out of order")
        row = tuple(map(int,fields[3:]))
        if t==0:
            record = dict(case=case,bad=0,mmio=0,first={},changes=[],retirements=[])
            result.append(record)
            last = [BASE,0,0]
        bad = [i for i,(a,b) in enumerate(zip(expected(case,t),row,strict=True)) if a!=b]
        record["bad"] += bool(bad)
        record["mmio"] += any(i<9 for i in bad)
        for i in bad:
            record["first"].setdefault(FIELDS[i],[t,expected(case,t)[i],row[i]])
        if row[2]!=last[0]:
            record["changes"].append([t,row[2]-BASE])
        if row[10:12]!=tuple(last[1:]):
            record["retirements"].append([t,row[10]-last[1],row[11]-last[2]])
        last = [row[2],*row[10:12]]
    return result


def build(raw):
    return dict(**inventory(),trace=digest(raw),cases=evaluate(raw.decode("ascii").splitlines()))


def score(doc):
    if any(doc[k]!=v for k,v in inventory().items()):
        raise ValueError("wrong source")
    reference = build(("\n".join(prediction())+"\n").encode())
    if doc!=reference:
        raise ValueError("different trace or unresolved model fields, inspect case report")
    losses, cases = Counter(), Counter()
    for case,entry in enumerate(doc["cases"]):
        for policy in POLICIES:
            wrong = 0
            for (t,p,f),(_,r,op,_) in zip(entry["retirements"],schedule(case,policy),strict=True):
                wrong += (t,p,f)!=(wall(case,r),int(op=="P"),int(op=="F"))
            losses[policy] += wrong
            cases[policy] += wrong>0
    return dict(cases=len(CASES),samples=sum(1 for _ in ticks()),commands=sum(map(length,CASES)),
                bad_cases=cases,bad_commands=losses,unresolved=0)


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--build",type=Path)
    args = parser.parse_args()
    out = build(args.build.read_bytes()) if args.build else score(json.loads(ARCHIVE.read_bytes()))
    print(json.dumps(out,separators=(",",":")))
