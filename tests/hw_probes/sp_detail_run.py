"""Run one discarded-primer detail change on the same guest and warm workload."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import subprocess
import tempfile

from sp_detail_plan import KEYS,PLAN,freeze
from sp_polarity import change,inspect,carry,digest,old,ref,require
from sp_polarity_check import verify_plan

def arm(runner,image,key,change_detail):
    _,p,pad,gap,action,silent,_ = key
    token = old.token(22)
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)/"boot.z64"
        with path.open("wb") as f:
            f.write(image)
            f.seek(0x03f00fc0)
            f.write(token.to_bytes(8,"big"))
        args = [runner,path,"50000000","--pipeline"]
        if change_detail:
            args.append("--primer-detail")
        proc = subprocess.run(args,timeout=120,capture_output=True,check=True)
    lines = proc.stderr.splitlines(keepends=True)
    require(len(lines)==122+480,"bad trace size")
    samples = [list(map(int,line.split()[1:])) for line in lines[:120]]
    require(all(line.startswith(b"SPPRIME ") for line in lines[:120]),"wrong cold snapshots")
    require(lines[120].startswith(b"SPDETAIL ") and lines[121].startswith(b"SPEND "),"missing boundaries")
    pc,step,cycle,detail = map(int,lines[120].split()[1:])
    end = list(map(int,lines[121].split()[1:]))
    require(pc==(0x800023f8 if silent else 0x80002ed8) and
            detail==0x01010202^(1024 if change_detail else 0),"wrong primer change")
    require(all(x[2] in (0,1024) and x[0]<y[0] and x[1]<y[1] for x,y in
                zip(samples,samples[1:]+[[step,cycle]],strict=True)), "early change")
    cold = dict(bits="".join(str(x[2]>>10) for x in samples),call=[pc,step,cycle],
                trace=digest(b"".join(lines[:120])))
    raw = b"".join(lines[122:])
    steps,rows = old.decode_candidate(carry.PADDED[pad*8],token,proc.stdout,silent)
    result = inspect(raw,{r[1:3]:r[6] for r in rows},p,gap,action,steps)
    primer = proc.stdout.splitlines()[1]
    require(primer.startswith(b"RATTLEN64_WARM_PRIMER steps="),"primer")
    samples = old.queue.snapshots(raw,p,steps)
    first = samples[0]
    clocks = [[s.step,s.cycles,s.tick,s.count] for t in samples
              for s in (t.store,t.posted,t.sample,t.result)]

    warm = dict(**result,timeline=digest(old.queue.compact(clocks).encode()),last=clocks[-1],
                primer=int(primer.split(b"=")[1]),marker=[],
                first=[first.store.step,first.store.cycles,first.store.tick,first.store.count])


    require(warm["primer"]==end[0] and end[2]==end[1]*6+p,"primer clocks")
    return dict(cold=cold,end=end,warm=warm)


def run(inputs,runners,workers,held):
    if held:
        from sp_detail_check import PIN
        plan = old.read(PLAN,PIN)
        require(freeze(runners,plan["controls"])==plan,"identity")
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
            return arm(runner,images[key[2:]],key,held)
        with ThreadPoolExecutor(workers) as pool:
            return list(pool.map(pair,KEYS))


if __name__=="__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("inputs",type=Path)
    cli.add_argument("runners",type=Path)
    cli.add_argument("--workers",default=4,type=int)
    cli.add_argument("--held",action="store_true")
    args = cli.parse_args()
    print(json.dumps(run(args.inputs,args.runners,args.workers,args.held),separators=(",",":")))
