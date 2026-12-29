"""Model-only paired VI mode change during the reference. Restore before stores."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import subprocess
import tempfile

from sp_blank_plan import PLAN,RESULT,forecast,old,digest,ref
from sp_reference import carry,COMBOS,SKIPS,change,displaced,inspect,require
from sp_skip import PLAN as IMAGES
from sp_skip_check import PIN as IMAGES_PIN

PIN = "c3eb4e77127f95451efefe7ffcefe93c1885ba51e89a595e7084e904a0afb2f7"
RUNNERS = {"overlap":"ec7b95df8badd0506696773093ca990d616f893cbed0aff54f84f5be8329fb8a",
           "wait":"382f08c7fba7ba0f9e260a15fdd8ab47636aaf111c360e517aebf9575c365e5a"}


def host(lines,blank):
    require(len(lines)==25 and lines[0].startswith(b"SPVI ") and
            lines[22].startswith(b"SPVI "),"mode control")
    markers = [list(map(int,lines[i].split()[1:])) for i in (0,22)]
    rows = [list(map(int,line.split()[1:])) for line in lines if line.startswith(b"SPREF ")]
    require(len(rows)==23,"observation length")
    ctrl = 0x320c if blank else 0x320e
    for index,record in zip((0,21),markers,strict=True):
        require(record[:3]==rows[index][:3] and record[3:]==([ctrl,0x320e] if index else [0x320e,ctrl]),
                "wrong intervention")
    for j,r in enumerate(rows):
        require(len(r)==26 and r[0]==rows[0][0]+j and r[1]==0x80000d00+4*j and r[4]==r[2]*6+6
                and r[15]==(ctrl if j<21 else 0x320e) and r[16:21]==[1048576,320,0x2501ff,0x6c02ec,3093],
                "reference state")
    return dict(markers=markers,entry=digest(json.dumps(rows[0][:15]+rows[0][16:]).encode()),
                durations=[b[2]-a[2] for a,b in zip(rows,rows[1:])],
                slots=[rows[j+1][7] for j in (7,11,14,19)])


def trial(image,runner,key,ordinal,blank):
    _,p,pad,gap,action,silent,status = key
    token = old.token(ordinal)
    with tempfile.TemporaryDirectory() as folder:
        cart = Path(folder)/"boot.z64"
        with cart.open("wb") as f:
            f.write(image)
            f.seek(0x03f00fc0)
            f.write(token.to_bytes(8,"big"))
        args = [runner,cart,"50000000","--pipeline"]
        if blank:
            args.append("--blank-window")
        proc = subprocess.run(args,capture_output=True,timeout=120,check=True)
    steps,rows = old.decode_candidate(carry.PADDED[8*pad+status],token,proc.stdout,silent)
    lines = proc.stderr.splitlines(keepends=True)
    window = host(lines[:25],blank)
    sample = inspect(b"".join(lines[25:]),{r[1:3]:r[6] for r in rows},p,gap,action,steps)
    return dict(host=window,sample=dict(key=key,**sample))


def run(root,binaries,workers):
    plan = old.read(PLAN,PIN)
    require(forecast()==plan,"different plan")
    paths = {name:(binaries/name/"sp6").resolve() for name in RUNNERS}
    require(all(digest(path.read_bytes())==RUNNERS[k] for k,path in paths.items()),"runner")
    panel,images = old.read(RESULT),old.read(IMAGES,IMAGES_PIN)
    with ref.registered(carry.PADDED,carry.Checker,carry.COMMAND):
        source = ref.images(root,carry.PADDED,carry.matched)
        def job(target):
            label,i = target["label"],target["index"]
            key = panel["results"][label][i]["key"]
            policy,p,pad,gap,action,silent,status = key
            require(not silent and p==6,"profile")
            index = SKIPS.index(int(label.split("/")[1]))
            image = displaced(change(source[8*pad+status,False],gap,action),SKIPS[index])
            require(digest(image)==images["images"][i][index],"wrong image")
            return [[trial(image,paths[policy],key,n,blank) for blank in (False,True)]
                    for n in (23,24)]
        with ThreadPoolExecutor(workers) as pool:
            pairs = list(pool.map(job,plan["targets"]))
    return dict(plan=PIN,runners=RUNNERS,pairs=pairs)


if __name__=="__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("inputs",type=Path)
    cli.add_argument("runners",type=Path)
    cli.add_argument("--workers",type=int,default=4)
    args = cli.parse_args()
    print(json.dumps(run(args.inputs,args.runners,args.workers),separators=(",",":")))
