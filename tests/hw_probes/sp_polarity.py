"""Hold the first dispatch PC fixed while crossing polarity, gap, and delay."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
from pathlib import Path
from struct import pack
import subprocess
import tempfile

from sp_dispatch import PLAN,ROOT,boot,carry,digest,old,ref,require,study
from sp_dispatch_check import PIN
from edges import ACTIONS,pack as context

POS = 0x1960+0x6c8-0x400
COMBOS = tuple(product(range(3),(17,18,19),(2,3),(False,True),(False,True)))
FORECAST = ROOT/"sp-polarity-plan.json"
CALIBRATION = ROOT/"sp-polarity-controls.json"
HELD = ROOT/"sp-polarity-results.json"


def dispatch(gap,action):
    require(gap in (17,18,19) and action in (2,3),"dispatch")
    return pack(">6I",0x340f0556,0x34180000|(8 if action==3 else 16),0x25030010,
                0x340e0000|(16 if action==3 else 8),0x0c000300,0x24b00000|(340-4*gap))


def change(image,gap,action):
    require(image[POS:POS+24]==dispatch(18,2) and image[POS+24:POS+48]==dispatch(18,3),
            "wrong repeat dispatches")
    if (gap,action)==(18,2):
        return image
    result = bytearray(image)
    result[POS:POS+24] = dispatch(gap,action)
    result[16:24] = pack(">II",*boot.compute_cic6102_crc(result))
    expected = {POS+7,POS+15} if action==3 else set()
    if gap!=18:
        expected.add(POS+23)
    require({i for i in range(POS,POS+24) if image[i]!=result[i]}==expected and
            image[24:POS]==result[24:POS] and image[POS+24:]==result[POS+24:],"layout")
    return bytes(result)


def jobs(calibrate):
    policies = ("wait",) if calibrate else ("overlap","wait")
    return [(policy,p,*combo) for policy,p in product(policies,ref.PHASES)
            for combo in COMBOS if not calibrate or combo[1:3]==(17,2)]


def schedule(gap,action):
    return [(gap,action) if j%40==0 else pair for j,pair in enumerate(ref.schedule(0))]


def inspect(raw,words,p,gap,action,steps,flip=False):
    (header,first,_),expected = ref.layout(0)
    require(words.keys()==expected.keys() and words[header,0]==expected[header,0],"signature")
    samples = old.queue.snapshots(raw,p,steps)
    for j,(trial,(delay,op)) in enumerate(zip(samples,schedule(gap,action),strict=True)):
        if flip and j==0:
            op = 5-op
        value = words[first+j//10,j%10]
        require((value^context(*ACTIONS[op]))&~1024==0,"context")
        old.queue.verify(trial,delay,op,value)
        if op<2 or delay in (16,24):
            require(value==context(*ACTIONS[op])^(1024 if delay==16 else 0),"control")
    frames = [(t.store,t.posted,t.sample,t.result) for t in samples]
    return dict(reference=[words[header,i] for i in range(1,8)],steps=steps,
                issue="".join(str(t.posted.issue%9) for t in samples),
                bits="".join(str(t.result.t8>>10&1) for t in samples),
                trace=digest(old.queue.compact(frames).encode()))


def execute(key,images,runners,ordinal):
    policy,p,pad,gap,action,silent,status = key
    challenge = old.token(ordinal)
    with tempfile.TemporaryDirectory() as folder:
        cart = Path(folder)/"boot.z64"
        with cart.open("wb") as f:
            f.write(images[key[2:]])
            f.seek(0x03f00fc0)
            f.write(challenge.to_bytes(8,"big"))
        proc = subprocess.run([runners[policy][p],cart,"50000000","--pipeline"],
                              capture_output=True,timeout=120,check=True)
    group = carry.PADDED[pad*8+status]
    steps,rows = old.decode_candidate(group,challenge,proc.stdout,silent)
    words = {r[1:3]:r[6] for r in rows}
    return dict(key=list(key),**inspect(proc.stderr,words,p,gap,action,steps))


def run(root,paths,mode,workers):
    runners = {name:dict(zip(ref.PHASES,sub,strict=True))
               for name,sub in (("overlap",paths[:3]),("wait",paths[3:]))}
    binaries = {k:[digest(p.read_bytes()) for p in v.values()] for k,v in runners.items()}
    prior = old.read(PLAN,PIN)
    require(binaries["overlap"]==prior["runners"],"overlap binaries")
    with ref.registered(carry.PADDED,carry.Checker,carry.COMMAND):
        originals = ref.images(root,carry.PADDED,carry.matched)
        images = {}
        for key in COMBOS:
            pad,gap,action,silent,status = key
            source = originals[8*pad+status,silent]
            require(digest(source)==prior["images"][f"original{pad}"][2*status+silent],"image")
            images[key] = change(source,gap,action)
        hashes = [digest(images[k]) for k in COMBOS]
        require(len(set(hashes))==72,"duplicate images")
        if mode=="held":
            from sp_polarity_check import verify_plan
            plan = verify_plan()
            require(binaries==plan["runners"] and hashes==plan["images"],"frozen scope")
        ordinal = 20 if mode=="controls" else 21
        with ThreadPoolExecutor(workers) as pool:
            reports = list(pool.map(lambda k:execute(k,images,runners,ordinal),jobs(ordinal==20)))
    return dict(ordinal=ordinal,runners=binaries,images=hashes,runs=reports)


if __name__=="__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("mode",choices=("controls","held"))
    cli.add_argument("inputs",type=Path)
    cli.add_argument("binaries",nargs=6,type=Path)
    cli.add_argument("--workers",type=int,default=4)
    args = cli.parse_args()
    print(json.dumps(run(args.inputs,[p.resolve() for p in args.binaries],args.mode,args.workers),
                     separators=(",",":")))
