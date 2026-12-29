"""Offline intervention at the first warm dispatch after an identical primer."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import subprocess
import tempfile

from sp_flip_plan import KEYS,PLAN,RESULT,freeze,FROZEN,PATCH
from sp_polarity import change,inspect,carry,digest,old,ref,require
from sp_polarity_check import verify_plan

PIN = "fb7aae334b081f3f8e1dbb006721da7f520ca13870042c91bd9ac7132988f389"


def arm(runner,image,key,flip):
    _,p,pad,gap,action,silent,_ = key
    token = old.token(22)
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)/"boot.z64"
        with path.open("wb") as f:
            f.write(image)
            f.seek(0x03f00fc0)
            f.write(token.to_bytes(8,"big"))
        args = [runner,path,"50000000","--pipeline"]
        if flip:
            args.append("--sp-flip")
        proc = subprocess.run(args,timeout=120,capture_output=True,check=True)
    raw = proc.stderr
    marker = []
    if flip:
        line,raw = raw.split(b"\n",1)
        label,*values = line.split()
        require(label==b"SPFLIP","missing marker")
        marker = list(map(int,values))
    steps,rows = old.decode_candidate(carry.PADDED[pad*8],token,proc.stdout,silent)
    result = inspect(raw,{r[1:3]:r[6] for r in rows},p,gap,action,steps,flip)
    primer = proc.stdout.splitlines()[1]
    require(primer.startswith(b"RATTLEN64_WARM_PRIMER steps="),"primer")
    samples = old.queue.snapshots(raw,p,steps)
    first = samples[0]
    clocks = [[s.step,s.cycles,s.tick,s.count] for t in samples
              for s in (t.store,t.posted,t.sample,t.result)]
    require(not flip or marker[0]<first.store.step,"late intervention")
    return dict(**result,timeline=digest(old.queue.compact(clocks).encode()),last=clocks[-1],
                primer=int(primer.split(b"=")[1]),marker=marker,
                first=[first.store.step,first.store.cycles,first.store.tick,first.store.count])


def run(inputs,runners,workers):
    plan = old.read(PLAN,PIN)
    require(freeze(runners)==plan,"binary identity")
    previous = verify_plan()
    with ref.registered(carry.PADDED,carry.Checker,carry.COMMAND):
        base = ref.images(inputs,carry.PADDED,carry.matched)
        images = {}
        for i,key in enumerate(KEYS[:36]):
            pad,gap,action,silent,status = key[2:]
            image = change(base[8*pad,silent],gap,action)
            require(digest(image)==previous["images"][2*i],"guest mismatch")
            offset = 0x33b8 if silent else 0x3200
            xor_word = "00461026" if silent else "00471026"
            block = "304300012610ffff1060000200021042"+xor_word+"1600fffb30430001"
            require(image[offset-8:offset+20]==bytes.fromhex(block),"telemetry CRC loop")
            images[key[2:]] = image
        def pair(key):
            runner = (runners/key[0]/f"sp{key[1]}").resolve()
            return [arm(runner,images[key[2:]],key,flip) for flip in (False,True)]
        with ThreadPoolExecutor(workers) as pool:
            return dict(plan=PIN,pairs=list(pool.map(pair,KEYS)))


if __name__=="__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("inputs",type=Path)
    cli.add_argument("runners",type=Path)
    cli.add_argument("--workers",default=4,type=int)
    args = cli.parse_args()
    print(json.dumps(run(args.inputs,args.runners,args.workers),separators=(",",":")))
