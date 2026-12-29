"""Freeze guest-delay predictions from only zero controls and a service recurrence."""
from argparse import ArgumentParser
from itertools import product
import json
from pathlib import Path

from audit_pair import digest,require
from vi_delay_run import IMAGES, PROFILES, REPEATS, decode, service
from vi_phase import difference

PLAN = service.loads.TOOL/"vi-delay-plan.json"
ARMS = range(5)


class Buffer(bytes):
    def read_bytes(self):
        return bytes(self)


def shift(seed,arm):
    require(type(arm) is int and arm in ARMS, "bad delay")
    shifted = list(seed)
    ticks = 6*(arm%4)
    base, shifted[0] = divmod(seed[0]+ticks,18)
    for field in (1,2,4,6):
        shifted[field] -= 18*base
    shifted[8] += ticks
    require(shifted[8] < service.HALF, "crossed half-line")
    return shifted


def entry(first,arm):
    n = arm%4
    step,cycles,tick,count = first
    require(count == (cycles//2)&0xffffffff, "unexpected count phase")
    return [[s+n for s in step],cycles+n,tick+6*n,((cycles+n)//2)&0xffffffff]


def predict(control):
    seed,trace,guest = control["observed"]
    before,a,b = service.replay(seed)
    require(trace == before and service.guest(b) == guest, "zero trace disagrees")
    rows = []
    for arm in ARMS:
        moved = shift(seed,arm)
        after,c,d = service.replay(moved)
        rows.append(dict(observed=[moved,after,service.guest(d)],entry=entry(control["entry"],arm),
                         setup=difference(a,c),measured=difference(b,d),
                         components=service.totals(d)))
    return rows


def collect(folder,order,profile,token):
    raw = (folder/"trace").read_bytes()
    out = (folder/"out").read_bytes()
    visits = decode(out,token,profile)
    prefix,tag,rest = raw.partition(b"VIP 152 ")
    require(bool(tag), "missing target")
    marker, = [x for x in raw.splitlines() if x.startswith(b"VISEED ")]
    first = next(service.loads.points(tag+rest.partition(b"\n")[0]))
    observed = service.reduce_trace(folder/"trace",Buffer(marker),order)
    require(observed[-1] == visits[4][3], "guest count mismatch")
    start = [first[j] for j in (3,16,10,9)]
    return dict(observed=observed,entry=start,prefix=digest(prefix),
                primer=out.splitlines()[1].decode(),early=visits[:4])


def controls(root):
    tokens = {(p,i):(root/f"{p}-{i}.token").read_bytes()
              for p,i in product(PROFILES,range(REPEATS))}
    require(len(set(tokens.values())) == len(tokens) and
            all(len(t)==8 and int.from_bytes(t[:4],"big") and int.from_bytes(t[4:],"big")
                for t in tokens.values()), "bad controls")
    data = {}
    for order,profile in product(service.BINARIES,PROFILES):
        name = f"{order}-{profile}"
        group = [collect(root/f"{name}-{i}-0",order,profile,tokens[profile,i]) for i in range(REPEATS)]
        meta = [(row.pop("prefix"),row.pop("primer"),row["entry"].pop(0)) for row in group]
        require(all(row == group[0] for row in group), "variable zero clocks")
        group[0]["entry"].insert(0,[m[2] for m in meta])
        group[0]["paired"] = [list(m[:2]) for m in meta]
        data[name] = group[0]
    return dict(images=IMAGES,runners=service.BINARIES,challenge=digest(b"".join(tokens.values())),
                controls=data,targets={k:predict(v) for k,v in data.items()})


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("root",type=Path)
    args = cli.parse_args()
    print(json.dumps(controls(args.root),separators=(",",":")))
