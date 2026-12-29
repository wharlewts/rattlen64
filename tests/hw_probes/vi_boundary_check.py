"""Run or verify the closest signed VI row changes on private model challenges."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import tempfile
import json

from vi_boundary import FORECAST,TOOL,digest,freeze,require,service
from vi_transfer import collect,IMAGES,profile
from vi_transfer_run import load
from check_vi_delay import CONTROL

PIN = "ebad59373b49615311a11f5e3b67d2ee3b2f5255dbd6b0f1bdbaf3ab90804c3c"
BINARIES = {"00":"913ab7b7e77f60d2f6865833bb5bca2476692bf3a212b831dedf2d7853ce9f5d",
            "11":"b8504776be3097cce6194616a2a3fdf110ff7b31a4b159f4c0b468599aac2227"}
RESULT = TOOL/"vi-boundary-result.json"


def split(raw):
    history,original = bytearray(),bytearray()
    for line in raw.splitlines(keepends=True):
        if line.startswith(b"VIROW "):
            n,pc,row = map(int,line.split()[1:])
            j = len(history)
            require(n==2048-j//2 and pc==(0x80000a88,0x80000ab4)[j%2], "wrong sample")
            history.append(row)
        else:
            original.extend(line)
    require(len(history)==4096,"row count")
    return bytes(history),bytes(original)


def execute(args,key,shift):
    order,name,arm = key[:2],key[3:-2],int(key[-1])
    case,silent = int(name[5:9]),name.endswith("-silent")
    image = load(args.images,case,silent)
    require(profile(case,silent)==name and digest(image)==IMAGES[name],"image")
    root = args.controls
    token = (root/f"{name}-2.token").read_bytes()
    original = root/f"{order}-{name}-2-{arm}"
    with tempfile.TemporaryDirectory() as temp:
        cart = Path(temp)/"boot.z64"
        with cart.open("wb") as f:
            f.write(image)
            f.seek(CONTROL-8)
            f.write(token+arm.to_bytes(4,"big"))
        cmd = [(args.runners/order).resolve(),cart,"50000000","--pipeline",str(8192+shift)]
        proc = subprocess.run(cmd,check=True,capture_output=True,timeout=120)
    rows,raw = split(proc.stderr)
    sub = args.output/f"{key}-{shift}"
    sub.mkdir()
    (sub/f"{name}-2.token").write_bytes(token)
    folder = sub/original.name
    folder.mkdir()
    (folder/"trace").write_bytes(raw)
    (folder/"rows").write_bytes(rows)
    (folder/"out").write_bytes(proc.stdout)
    if not shift:
        require(proc.stdout==(original/"out").read_bytes() and raw==(original/"trace").read_bytes(),
                "observer changed run")
    sample = collect(sub,order,case,silent,2,arm)
    return sample,rows


def trial(args,job):
    key,target = job
    result = []
    for cell in target["cells"]:
        sample,rows = execute(args,key,cell["shift"])
        if not result:
            base,control = rows,sample
        require(control["entry"]==sample["entry"] and control["before"]==sample["before"],"prefix")
        changed = [i for i,(x,y) in enumerate(zip(base,rows,strict=True)) if x!=y]
        result.append(dict(shift=cell["shift"],observed=sample["observed"]+[digest(rows)],
                           row=rows[target["boundary"][1]], count=len(changed),
                           first=changed[0] if changed else None))
    return key,result


def verify(plan,report):
    require(digest(FORECAST.read_bytes())==PIN==report["plan"] and freeze()==plan,"plan")
    require(report["runners"]==BINARIES,"runner")
    require(report["observations"].keys()==plan["targets"].keys(),"missing arm")
    for key,target in plan["targets"].items():
        for cell,actual in zip(target["cells"],report["observations"][key],strict=True):
            elapsed = target["cells"][0]["observed"][0][8]
            encoded = 8192+cell["shift"]
            require(0<=encoded<=16384 and 8192<=elapsed+encoded<2**32
                    and 0<=elapsed+encoded-8192==actual["observed"][0][8]<17875,"phase wrap")
            first = target["boundary"][1] if cell["count"] else None
            require(actual==dict(cell,first=first),f"prediction mismatch {key} {cell['shift']}")


def chronology(output,plan):
    for key,target in plan["targets"].items():
        for cell in target["cells"]:
            path = output/f"{key}-{cell['shift']}"/(key[:-1]+"2-"+key[-1])
            rows = (path/"rows").read_bytes()
            require(len(rows)==4096 and digest(rows)==cell["observed"][3]
                    and rows==bytes(sorted(rows)), "unexpected row reversal")
            trace = (path/"trace").read_bytes()
            clocks = [tuple(map(int,(p[4],p[11],p[17]))) for line in trace.splitlines()
                      if line.startswith(b"VIP 180 ") for p in [line.split()]]
            require(len(clocks)==12288 and all(x<y for a,b in zip(clocks,clocks[1:])
                    for x,y in zip(a,b,strict=True)), "nonmonotonic clocks")


if __name__=="__main__":
    cli = ArgumentParser(description=__doc__)
    for field in ("images","runners","controls","output"):
        cli.add_argument("--"+field,type=Path)
    cli.add_argument("--workers",type=int,default=1)
    args = cli.parse_args()
    plan = service.loads.read(FORECAST)
    if args.output:
        require(digest(FORECAST.read_bytes())==PIN,"plan")
        require(all(digest((args.runners/o).read_bytes())==v for o,v in BINARIES.items()),"runner")
        args.output.mkdir(mode=0o700)
        with ThreadPoolExecutor(args.workers) as pool:
            results = dict(pool.map(lambda job:trial(args,job), plan["targets"].items()))
        report = dict(plan=PIN,runners={o:digest((args.runners/o).read_bytes()) for o in ("00","11")},
                      observations=results)
        chronology(args.output,plan)
        print(json.dumps(report,separators=(",",":")))
    else:
        report = service.loads.read(RESULT)
    verify(plan,report)
    if not args.output:
        print("48 signed boundary checks passed")
