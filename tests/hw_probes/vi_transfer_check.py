"""Compare held inputs with a predeclared plan and verify the paired controls."""
from argparse import ArgumentParser
import json
from pathlib import Path

from audit_pair import digest,require
from vi_transfer import PLAN,IMAGES,RUNNERS,REPEATS,collect,controls,forecast,service,variants

PIN = "ad0092b9746fc24b0576593183d6d927b7ada9070ab1d2b278b6f88e412e00d5"
RESULT = service.loads.TOOL/"vi-transfer-result.json"


def build(root,plan,pin):
    require(controls(root) == plan,"private controls")
    obs = {}
    for order,case,silent,name in variants():
        obs[name] = []
        for arm in range(1,5):
            group = [collect(root,order,case,silent,i,arm) for i in range(REPEATS)]
            if arm==4:
                for i in range(REPEATS):
                    for part in ("trace","out"):
                        require((root/f"{name}-{i}-0"/part).read_bytes() ==
                                (root/f"{name}-{i}-4"/part).read_bytes(),"sham changed")
            obs[name].append(group)
    return dict(plan=pin,observations=obs)


def assess(group,control,target,arm):
    steps,*clocks = target["entry"]
    for i,r in zip(range(REPEATS),group,strict=True):
        before,full = control["paired"][i]
        require(r["before"]==before, "earlier guest or model trace changed")
        require((r["full"]==full)==(arm==4), "wrong sham identity")
        require(r["entry"]==[steps[i],*clocks], "entry or Count")
        require(r["observed"]==target["observed"], "trace, seed or sum")


def verify(plan,result,pin=PIN):
    require(digest((json.dumps(plan,separators=(",",":"))+"\n").encode())==result["plan"]==pin,"plan")
    require(plan["images"]==IMAGES and plan["runners"]=={str(i):v for i,v in RUNNERS.items()},"builds")
    obs = result["observations"]
    require(obs.keys()==plan["targets"].keys()==plan["controls"].keys()==
            {k for _,_,_,k in variants()},"incomplete panel")
    totals = {}
    for _,case,_,name in variants():
        control = plan["controls"][name]
        rows = forecast(case,control)
        require(rows==plan["targets"][name],"forecast changed")
        for arm,group in zip(range(1,5),obs[name],strict=True):
            assess(group,control,rows[arm],arm)
        totals[name] = [r["observed"][-1] for r in rows]
    return totals


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--build",type=Path)
    cli.add_argument("--fresh-plan",type=Path)
    args = cli.parse_args()
    if args.fresh_plan and not args.build:
        cli.error("--fresh-plan requires --build")
    plan = service.loads.read(args.fresh_plan or PLAN)
    pin = digest(args.fresh_plan.read_bytes()) if args.fresh_plan else PIN
    panel = build(args.build,plan,pin) if args.build else service.loads.read(RESULT)
    totals = verify(plan,panel,pin)
    print(json.dumps(panel if args.build else totals,separators=(",",":")))
