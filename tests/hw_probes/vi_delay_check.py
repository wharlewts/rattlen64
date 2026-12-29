"""Reduce held guest delays and compare with the frozen zero-only predictions."""
from argparse import ArgumentParser
from itertools import product
import json
from pathlib import Path

from audit_pair import digest,require
from vi_delay import PLAN, ARMS, IMAGES, PROFILES, REPEATS, collect, controls, predict, service

PIN = "d2e86c22ac32eb49f5dad1fb1bcc463183e684cedeb37941028762da1bfd184a"
RESULT = service.loads.TOOL/"vi-delay-result.json"


def check(plan):
    require(plan["images"] == IMAGES and plan["runners"] == service.BINARIES, "builds")
    require(set(plan["controls"]) == set(plan["targets"]) ==
            {f"{o}-{p}" for o,p in product(service.BINARIES,PROFILES)}, "coverage")
    for name,control in plan["controls"].items():
        require(plan["targets"][name] == predict(control), "prediction")


def assess(row,control,target,i):
    require([row["prefix"],row["primer"]] == control["paired"][i]
            and row["early"] == control["early"], "earlier case changed")
    steps,*clocks = target["entry"]
    require(row["entry"] == [steps[i],*clocks], "unexpected entry")
    require(row["observed"] == target["observed"], "service mismatch")


def build(root,plan,pin):
    require(controls(root) == plan, "private controls disagree")
    result = {}
    for order,profile in product(service.BINARIES,PROFILES):
        name = f"{order}-{profile}"
        result[name] = []
        for arm in ARMS[1:]:
            rows = []
            for i in range(REPEATS):
                token = (root/f"{profile}-{i}.token").read_bytes()
                folder = root/f"{name}-{i}-{arm}"
                row = collect(folder,order,profile,token)
                if arm == 4:
                    for part in ("trace","out"):
                        require((folder/part).read_bytes() == (root/f"{name}-{i}-0"/part).read_bytes(),
                                "masked sham changed")
                rows.append(row)
            result[name].append(rows)
    return dict(plan=pin,observations=result)


def verify(plan,panel,pin=PIN):
    require(digest((json.dumps(plan,separators=(",",":"))+"\n").encode()) == pin, "plan changed")
    check(plan)
    obs = panel["observations"]
    require(panel["plan"] == pin and obs.keys() == plan["targets"].keys(), "panel")
    for name,rows in obs.items():
        for arm,group in zip(ARMS[1:],rows,strict=True):
            for i,row in zip(range(REPEATS),group,strict=True):
                assess(row,plan["controls"][name],plan["targets"][name][arm],i)
    return {k:[row["observed"][2] for row in v] for k,v in plan["targets"].items()}


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--build",type=Path)
    cli.add_argument("--fresh-plan",type=Path,help="private controls only, requires --build")
    args = cli.parse_args()
    if args.fresh_plan and not args.build:
        cli.error("--fresh-plan requires --build")
    pin = digest(args.fresh_plan.read_bytes()) if args.fresh_plan else PIN
    plan = service.loads.read(args.fresh_plan or PLAN)
    panel = build(args.build,plan,pin) if args.build else service.loads.read(RESULT)
    totals = verify(plan,panel,pin)
    print(json.dumps(panel if args.build else totals,separators=(",",":")))
