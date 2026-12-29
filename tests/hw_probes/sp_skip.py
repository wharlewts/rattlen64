"""Predict a phase-6 separator by skipping resident NOPs with fixed timed PCs."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor,ProcessPoolExecutor
from itertools import product
import json
from pathlib import Path
from struct import pack
import subprocess
import tempfile

from sp_polarity import COMBOS,ROOT,boot,change,execute,carry,ref,require,digest
from sp_polarity_check import verify_plan,FROZEN
from sp_polarity_plan import bit

SOURCE = ROOT/"probes/sp_skip.S"
PLAN = ROOT/"sp-skip-plan.json"
RESULT = ROOT/"sp-skip-results.json"
OFFSET = 0x1960+0x176c-0x400
SKIPS = (-1,0,1,2)  # -1 retains the original four NOPs
POLICIES = ("overlap","wait")


def fragment(skip):
    require(skip in SKIPS,"skip length")
    return bytes(16) if skip<0 else pack(">4I",0x10000001+skip,0,0,0)


def check_assembly():
    with tempfile.TemporaryDirectory() as tmp:
        obj,out = Path(tmp)/"skip.o",Path(tmp)/"skip.bin"
        for n in (0,1,2):
            subprocess.run(["mips-linux-gnu-gcc","-march=vr4300","-mfix4300","-mabi=32",
                            "-EB",f"-DSKIP={n}","-c",SOURCE,"-o",obj],check=True)
            subprocess.run(["mips-linux-gnu-objcopy","-O","binary","-j",".text.sp_skip",obj,out],check=True)
            require(out.read_bytes()==fragment(n),"assembled branch")


def displaced(source,n):
    require(source[OFFSET-4:OFFSET+32]==bytes.fromhex("00581025")+bytes(16)+
            bytes.fromhex("40096800 00000000 00000000 ac6e0000"),"changed store prologue")
    if n==-1:
        return source
    result = bytearray(source)
    result[OFFSET:OFFSET+16] = fragment(n)
    result[16:24] = pack(">II",*boot.compute_cic6102_crc(result))
    require(result[24:OFFSET]==source[24:OFFSET] and result[OFFSET+4:]==source[OFFSET+4:],
            "other instructions changed")
    return bytes(result)


def build(task):
    parent,gap,action,expected = task
    image = change(parent,gap,action)
    require(digest(image)==expected,"wrong parent")
    return [displaced(image,n) for n in SKIPS]


def inputs(root,workers):
    check_assembly()
    prior = verify_plan()
    source = ref.images(root,carry.PADDED,carry.matched)
    tasks = [(source[8*pad+int(status),silent],gap,action,prior["images"][i])
             for i,(pad,gap,action,silent,status) in enumerate(COMBOS)]
    with ProcessPoolExecutor(workers) as pool:
        return list(pool.map(build,tasks))


def targets():
    plan = verify_plan()
    forecasts = {}
    for policy,n in product(POLICIES,SKIPS):
        parent = plan["targets"][policy+"-6"]["issue"]
        residues = [(q-6*max(0,n))%9 for q in parent]
        outcomes = {f"{g}-{a}":[bit(q,g,a) for q in residues]
                    for g,a in product((17,18,19),(2,3))}
        forecasts[f"{policy}/{n}"] = dict(issue=residues,bits=outcomes)
    return forecasts


def freeze(images):
    prior = verify_plan()
    return dict(parent=FROZEN,source=digest(SOURCE.read_bytes()),ordinal=23,
                runners={k:prior["runners"][k][2] for k in POLICIES},
                images=[[digest(img) for img in group] for group in images],targets=targets())


def held(images,runners,workers):
    from sp_skip_check import PIN
    require(digest(PLAN.read_bytes())==PIN and freeze(images)==json.loads(PLAN.read_bytes()),"plan changed")
    results = {}
    with ThreadPoolExecutor(workers) as pool:
        for policy in POLICIES:
            require(digest(runners[policy].read_bytes())==verify_plan()["runners"][policy][2],"runner")
            for j,n in enumerate(SKIPS):
                group = {k:imgs[j] for k,imgs in zip(COMBOS,images,strict=True)}
                def job(key):
                    return execute((policy,6,*key),group,{policy:{6:runners[policy]}},23)
                results[f"{policy}/{n}"] = list(pool.map(job,COMBOS))
    return dict(plan=PIN,results=results)


if __name__=="__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("carry",type=Path)
    cli.add_argument("--workers",type=int,default=4)
    cli.add_argument("--held",nargs=2,type=Path)
    args = cli.parse_args()
    with ref.registered(carry.PADDED,carry.Checker,carry.COMMAND):
        data = inputs(args.carry,args.workers)
        if args.held:
            report = held(data,dict(zip(POLICIES,[p.resolve() for p in args.held])),args.workers)
        else:
            report = freeze(data)
    print(json.dumps(report,separators=(",",":")))
