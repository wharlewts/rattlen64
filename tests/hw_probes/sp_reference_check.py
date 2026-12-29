"""Reconstruct Count and DP deltas from the measured entry clocks and VI slot."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import json

from sp_reference import selected,RESULT,REPORT,PATCH,old,ref,digest,require
from sp_polarity_plan import phase

BINARIES = {"overlap":"a7358c9cc03ae644fdf504f5da8078dc8f7cea535cc5d22364069063bd08adfc",
            "wait":"a01696f8ec57f6da193228fbcc5c2775600eeb2907d41b28db82fa154137d627"}
RAM = (7,11,14,19)
DP = (10,15,17)
COUNT = (8,12,16,20)


def reduce(rows,raw,silent,status):
    require(len(rows)==23,"observer length")
    first = rows[7]
    for i,r in enumerate(rows):
        require(len(r)==26 and r[0]==rows[0][0]+i and r[1]==0x80000d00+4*i
                and r[4]==r[2]*6+6 and r[10]==0 and r[6]==first[6],"observer clocks")
        expected = [0]*6 if silent else [0x320e,0x100000,320,0x2501ff,0x6c02ec,3093]
        require(r[15:21]==expected and r[21]&0x20000,"VI state")
        if i in RAM:
            require(max(r[5],r[8],r[11])<=r[4] and r[9]==(511 if i==7 else 0),
                    "inherited wait or CPU row")
            require(silent or (r[12]==18 and r[13] in (157,158)),"VI row")
    require(raw[::2]==[rows[i][3] for i in COUNT],"Count register")
    if not status:
        require(raw[1::2]==[(rows[i+1][2]-1)*2//3 for i in DP],"DP register")
    half = rows[9][3]-rows[8][3]
    require(half in (0,1) and all(r[3]==raw[0]+(r[2]-rows[8][2]+half)//2 for r in rows[8:]),
            "Count phase")
    return dict(seed=[first[2]%6,first[4]-first[6],first[7],half],
                durations=[b[2]-a[2] for a,b in zip(rows,rows[1:])],
                slots=[rows[i+1][7] for i in RAM])


def build(private):
    panel = old.read(RESULT)
    entries = []
    for (_,label,i),rows in zip(selected(panel),private["rows"],strict=True):
        parent = panel["results"][label][i]
        entries.append(reduce(rows,parent["reference"],*parent["key"][-2:]))
    return {**private,"rows":entries}


def replay(seed,active):
    cycle,age,slot,half = seed
    anchor = cycle*6+6-age
    require(0<=cycle<6 and half in (0,1),"bad clock seed")
    cost = [47,1,6,6,6,1,1]
    dp,count,slots,waits = [],[],[],[]
    for i in range(7,22):
        delay = 1
        if i in RAM:
            tick = cycle*6+6
            arb = tick+(-tick)%9+54
            require(1<=slot<10,"outside VI window")
            request = anchor+4992+(slot-1)*2958
            due = request+(-request)%9
            wait = 0
            if due<=arb:
                slot += 1
                if active:
                    wait = max(0,due+99-arb)
            slots.append(slot)
            waits.append(wait)
            done = arb+wait+(90 if i==7 else 45)+84
            delay = (done+(-done)%6+12-tick)//6
        if i in DP:
            delay = 22+int(cycle%3==1)
            dp.append((cycle+delay-1)*2//3)
        if i in COUNT:
            if i==8:
                start = cycle
            count.append((cycle-start+half)//2)
        cost.append(delay)
        cycle += delay
    return cost,slots,waits,(ref.deltas(count,32),ref.deltas(dp,24))


def score(doc):
    panel = old.read(RESULT)
    require(doc["runners"]==BINARIES and doc["parent"]==digest(RESULT.read_bytes()) and
            doc["patch"]==digest(PATCH.read_bytes()),"changed scope")
    counts = Counter()
    for (name,label,i),entry in zip(selected(panel),doc["rows"],strict=True):
        parent = panel["results"][label][i]
        silent,status = parent["key"][-2:]
        raw = parent["reference"]
        cost,slots,waits,signature = replay(entry["seed"],not silent)
        require(cost==entry["durations"] and slots==entry["slots"],"service duration mismatch")
        require(signature[0]==ref.deltas(raw[::2],32),"Count mismatch")
        if not status:
            require(signature[1]==ref.deltas(raw[1::2],24),"DPC mismatch")
            require((phase(raw) is None)==(name=="abstention"),"changed cohort")
            counts[f"{name} {waits}"]+=1
            clock = entry
        else:
            require(clock==entry,"different observer timing")
    return dict(counts)


if __name__=="__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--build",type=Path)
    args = cli.parse_args()
    data = build(old.read(args.build)) if args.build else old.read(REPORT)
    summary = score(data)
    print(json.dumps(data if args.build else summary,separators=(",",":")))
