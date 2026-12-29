"""Signed minimum accumulator shifts changing any active VI row target."""
from vi_transfer import PLAN,geometry,variants,service
from vi_transfer_model import run,deadlines,mclock
from audit_pair import digest,require
import json


def events(seed,h,cost):
    t,_,_,_,line,slot,_,_,elapsed,early = seed
    start = t-elapsed
    active,offset = deadlines(h)
    for i in range(4096):
        while line+offset[slot] <= 9*(mclock(t)+6):
            if slot <= active:
                yield i,slot,t-start
            if slot==10:
                line += 35750
                slot = 11 if early else 0
            else:
                slot = (slot+1)%12
        t += 246+sum(cost[i%2][i//2])+(198 if i%2 else 60)


def row(t):
    return ((44+t//17875)//2*640)//2048


def threshold(r):
    return (2*((r*2048+639)//640)-44)*17875


def bounds(seed,h,cost):
    samples = list(events(seed,h,cost))
    out = []
    for direction in (-1,1):
        options = []
        for i,slot,t in samples:
            r = row(t)
            delta = threshold(r)-1-t if direction<0 else threshold(r+1)-t
            if 0 <= seed[8]+delta < 17875:
                options.append((abs(delta),i,slot,t,r,delta))
        if options:
            _,i,slot,t,r,d = min(options)
            out.append([d,i,slot,t,r,row(t+d)])
    return out


def scan():
    plan = service.loads.read(PLAN)
    for order,case,silent,name in variants():
        h = geometry(case)
        for arm,target in enumerate(plan["targets"][name][:4]):
            seed,trace,total = target["observed"]
            key,cost,_ = run(seed,h)
            require(key==trace and service.guest(cost[1])==total,"bad baseline")
            yield name,arm,seed,h,bounds(seed,h,cost)

TOOL = service.loads.TOOL
FORECAST = TOOL/"vi-boundary-plan.json"


def rows_for(seed,h,cost):
    last = seed[7]
    targets = {i:row(t) for i,_,t in events(seed,h,cost)}
    out = []
    for i in range(4096):
        last = targets.get(i,last)
        out.append(last)
    return bytes(out)


def predict(seed,h,delta):
    moved = seed.copy()
    moved[8] += delta
    require(0<=moved[8]<17875,"invalid shift")
    key,cost,_ = run(moved,h)
    rows = rows_for(moved,h,cost)
    return [moved,key,service.guest(cost[1]),digest(rows)],rows


def freeze():
    cases = list(scan())
    minima = [min((b[0] for *_,rs in cases for b in rs if b[0]*sign>0),key=abs)
              for sign in (-1,1)]
    out = {}
    for name,arm,seed,h,rs in cases:
        for boundary in rs:
            d,i,slot,t,r,next_row = boundary
            if d not in minima:
                continue
            sign = 1 if d>0 else -1
            cells = []
            for delta in (0,d-sign,d,d+sign):
                obs,rows = predict(seed,h,delta)
                if delta==0:
                    base = rows
                changed = [j for j in range(4096) if rows[j]!=base[j]]
                require((not changed if delta in (0,d-sign) else changed[0]==i and rows[i]==next_row),
                        "different row threshold")
                cells.append(dict(shift=delta,observed=obs,row=rows[i],count=len(changed)))
            out[f"{name}-{arm}"] = dict(boundary=boundary,cells=cells)
    # Restore the blank context marker used when the plan was frozen.
    patch = (TOOL/"vi-boundary.patch").read_bytes().replace(b"\n\n", b"\n \n")
    return dict(parent=digest(PLAN.read_bytes()),patch=digest(patch),
                minima=minima,targets=out)


if __name__=="__main__":
    print(json.dumps(freeze(),separators=(",",":")))
