"""Compare six synthetic immediate instructions with independent host expectations."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from prove_repeat_hits import tree_hash

HERE = Path(__file__).resolve().parent
BASE = "249596f47f7bf1b6f98a6e81340e8c0e185a8d3ce1d9b3dda6be9bc6eaddc40f"
EDITS = {
    "ori": ("rs_val | (imm_u16 as u64)","((rs_val as u32) as u64) | (imm_u16 as u64)"),
    "andi": ("rs_val & (imm_u16 as u64)","rs_val & imm_se"),
    "xori": ("rs_val ^ (imm_u16 as u64)","rs_val | (imm_u16 as u64)"),
    "lui": ("sign_ext32((imm_u16 as u32) << 16)","(imm_u16 as u64) << 16"),
    "addiu": ("let sum = (rs_val as u32).wrapping_add(imm_se as u32);\n            cpu.write_gpr(rt, sign_ext32(sum));",
              "let sum = (rs_val as u32).wrapping_add(imm_se as u32);\n            cpu.write_gpr(rt, sum as u64);"),
    "daddiu": ("0x19 => cpu.write_gpr(rt, rs_val.wrapping_add(imm_se))",
               "0x19 => cpu.write_gpr(rt, rs_val.wrapping_add(imm_u16 as u64))"),
}


def alter(crates,case):
    if case=="baseline":
        return
    path = crates/"vr4300/src/alu.rt"
    source = path.read_text()
    old,new = EDITS[case]
    if source.count(old)!=1:
        raise ValueError(case)
    path.write_text(source.replace(old,new))


def arith(op,a,imm,case):
    offset = imm-65536 if imm>=32768 else imm
    if op==9:
        x = (a+offset) % 2**32
        return x-2**32 if x>=2**31 and case!="addiu" else x
    if op==25:
        return a+(imm if case=="daddiu" else offset)
    if op==15:
        return (imm if case=="lui" else offset)*65536
    if op==12:
        return a & (offset if case=="andi" else imm)
    if op==13:
        return (a % 2**32 if case=="ori" else a) | imm
    if op==14:
        return a | imm if case=="xori" else a ^ imm
    raise ValueError(op)


def rows(case):
    for op in (13,12,14,15,9,25):
        for k,(value,imm) in enumerate([(2**31-1,1),(-2**31,65535),(-1,1),
                                       (0x12345678000000FF,32768),(0x12345678AAAA5555,65535),(0,32768)]):
            if op==9 and k in (3,4):
                continue
            for flag in ("false","true"):
                for rs,rt in ([(0,8),(0,0)] if op==15 else [(0,8),(9,8),(9,9),(9,0)]):
                    word = op*2**26+rs*2**21+rt*2**16+imm
                    result = arith(op,value if rs else 0,imm,case) % 2**64 if rt else 0
                    yield f"{word} {k} {flag} {result} true true true true true"


def response(text,case):
    expected = list(rows(case))
    if text!="\n".join(expected)+"\n":
        raise ValueError(f"unexpected guest result for {case}")
    diff = sum(x!=y for x,y in zip(expected,rows("baseline"),strict=True))
    return dict(case=case,rows=len(expected),changed=diff,output=sha256(text.encode()).hexdigest())


def run(source,case):
    with TemporaryDirectory(prefix="imm-check-") as folder:
        root = Path(folder)
        crates = root/"crates"
        shutil.copytree(source,crates,ignore=shutil.ignore_patterns("target"))
        if tree_hash(crates)!=BASE:
            raise ValueError("unexpected tree")
        alter(crates,case)
        tree = tree_hash(crates)
        package = root/"tools/lw_sw_witness"
        (package/"src").mkdir(parents=True)
        (package/"proofs").mkdir()
        for filename in ("Rattle.json","proofs/Lib.antt"):
            shutil.copy(HERE/filename,package/filename)
        shutil.copy(HERE/"immediate.rt",package/"src/main.rt")
        result = subprocess.run(["cargo-rattle","run"],cwd=package,text=True,capture_output=True,timeout=900)
        if result.returncode:
            raise RuntimeError(result.stderr[-2048:])
        return dict(tree=tree,**response(result.stdout,case))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--crates",required=True,type=Path)
    parser.add_argument("--workers",type=int,default=1)
    args = parser.parse_args()
    if args.workers<1:
        parser.error("positive worker count required")
    with ThreadPoolExecutor(args.workers) as pool:
        futures = [pool.submit(run,args.crates,n) for n in ("baseline",*EDITS)]
        cases = [future.result() for future in futures]
    print(json.dumps(dict(tree=BASE,witness=sha256((HERE/"immediate.rt").read_bytes()).hexdigest(),
                          cases=cases),indent=2))


if __name__ == "__main__":
    main()
