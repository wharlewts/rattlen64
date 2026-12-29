"""Make predictions for the three new positions from private zero controls."""
from argparse import ArgumentParser
from itertools import product
import json
from pathlib import Path

from audit_pair import digest,require
from vi_transfer_model import forecast,geometry
from vi_transfer_run import CASES,IMAGES,RUNNERS,SECOND,REPEATS,decode,service,profile

PLAN = service.loads.TOOL/"vi-transfer-plan.json"


def variants():
    for order,case,silent in product(SECOND,CASES,(False,True)):
        yield order,case,silent,order+"-"+profile(case,silent)


def reduce_points(rows,case,reg,guest):
    offset = 40+28*CASES[case][1]
    returns = 0x800008e8 if offset==152 else 0x80000904
    history = []
    running = 0
    for i in range(2048):
        six = [next(rows) for _ in range(6)]
        a,b,c,d,e,f = six
        if i == 0:
            first = [a[j] for j in (3,16,10,9)]
            zero = a[10]//18*18
        for pc,r in zip(service.loads.PCS,six,strict=True):
            require(r[:3]==(offset,0x80000000+pc,2048-i) and r[17]==returns
                    and r[4:8]==(geometry(case),0x80280000,0x80282c40,0x300000),"bad probe")
            require(r[3]==first[0]+44*i+(pc-0xa84)//4 and r[10]-first[2]==6*(r[16]-first[1])
                    and r[9]==(r[16]//2)&0xffffffff, "clock discontinuity")
        delta = (e[20]+e[21]-e[18]-e[19]) & 0xffffffff
        require(all(r[8]==running for r in six[:5]) and delta==d[16]-c[16]+8
                and f[8]==running+delta,"guest accumulation")
        running += delta
        for r in (a,b,c,d):
            t,bus,free,row,line,slot = r[10:16]
            history.append([t-zero,bus-zero,free-zero,row,line-zero,slot])
    require(next(rows,None) is None and running==guest,"wrong sample length or total")
    seed = history[0]+[reg[10]-zero,reg[11],reg[1],reg[12]]
    return first,[seed,service.trace_hash(history),running]


def collect(root,order,case,silent,i,arm):
    name = profile(case,silent)
    token = (root/f"{name}-{i}.token").read_bytes()
    folder = root/f"{order}-{name}-{i}-{arm}"
    raw,out = [(folder/x).read_bytes() for x in ("trace","out")]
    visits = decode(out,token,case,silent)
    index = CASES[case][1]
    tag = f"VIP {40+28*index} ".encode()
    prefix,matched,rest = raw.partition(tag)
    require(bool(matched), "missing snapshots")
    marker, = [x for x in raw.splitlines() if x.startswith(b"VISEED ")]
    reg = list(map(int,marker.split()[1:]))
    expected = service.FIXED.copy()
    expected[3] = geometry(case)
    require(len(reg)==16 and reg[0]==81 and reg[2:10]==expected and
            reg[12:14]==list(map(int,order)) and reg[14]&0x20000 and reg[15]==2048, "bad seed")
    points = b"\n".join(x for x in raw.splitlines() if x.startswith(tag))
    first,observed = reduce_points(service.loads.points(points),case,reg,visits[index][3])
    before = digest(out.splitlines()[1]+prefix+json.dumps(visits[:index]).encode())
    return dict(observed=observed,entry=first,before=before,full=digest(raw+out))


def controls(root):
    tokens = [(root/f"{name}-{i}.token").read_bytes() for name,i in product(IMAGES,range(REPEATS))]
    require(len(set(tokens)) == len(tokens) and all(len(t)==8 and int.from_bytes(t[:4],"big")
            and int.from_bytes(t[4:],"big") for t in tokens), "control challenge")
    zero,targets = {},{}
    for order,case,silent,key in variants():
        group = [collect(root,order,case,silent,i,0) for i in range(REPEATS)]
        steps = [row["entry"].pop(0) for row in group]
        paired = [[row.pop("before"),row.pop("full")] for row in group]
        require(all(row==group[0] for row in group),"variable zero")
        base = group[0]
        base["entry"].insert(0,steps)
        zero[key] = dict(**base,paired=paired)
        targets[key] = forecast(case,base)
    return dict(images=IMAGES,runners={str(i):v for i,v in RUNNERS.items()},
                challenge=digest(b"".join(tokens)),controls=zero,targets=targets)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    args = cli.parse_args()
    print(json.dumps(controls(args.root),separators=(",",":")))
