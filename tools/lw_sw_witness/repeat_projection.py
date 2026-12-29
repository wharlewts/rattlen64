"""Check isolated KSEG1 postconditions on unmodified and MI-cleared one-step results."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

import prove_repeat_hits as panel
import repeat_hits as hits

HERE = Path(__file__).resolve().parent
PLAN = "1051a58b9923121d0bca3dcd9dedd876d18b2d021c1859b4ba8983f920097e72"
PATHS = [(op,kind) for op in ("lw","sw") for kind in ("hit","clean_miss","invalid")]
NAMES = [f"project_{op}_{kind}" for op,kind in PATHS]
TARGET = "    n.step();\n    let regs ="
CHOOSE = """    if fetch != 0 { n.step(); }
    else if store {
        if k < 2 { rattlen64_n64::project_sw_hit(&mut n); }
        else if k == 2 { rattlen64_n64::project_sw_clean_miss(&mut n); }
        else { rattlen64_n64::project_sw_invalid(&mut n); }
    } else {
        if k < 2 { rattlen64_n64::project_lw_hit(&mut n); }
        else if k == 2 { rattlen64_n64::project_lw_clean_miss(&mut n); }
        else { rattlen64_n64::project_lw_invalid(&mut n); }
    }
    let regs ="""


def wrappers(source, fault):
    marker = "#![total]\n"
    if source.count(marker) != 1:
        raise ValueError("unexpected N64 crate header")
    imports = ""
    for (op,kind),name in zip(PATHS,NAMES,strict=True):
        spec = f"step_{op}_fetch_uncached_data_{kind}"
        if kind != "hit":
            imports += "ghost { from Rattle.rattlen64_n64.specs use "+spec+" };\n"
        source += f"\npub fn {name}(n: &mut N64)\n    ensures {{ {spec} n.old n.new }}\n{{\n    n.step();\n"
        if fault:
            source += "    n.bus.mi.mode &= !0x80u32;\n"
        source += "}\n"
    return source.replace(marker,marker+imports)


def classify(code, output):
    blocks = re.split("^error: ",output,flags=re.M)[1:]
    if not code and not blocks and re.search(r"^ +Proved .*`rattlen64_n64` \(",output,re.M):
        return "proved",[]
    marker = "the theorem of `rattlen64_n64` failed, so nothing is proved"
    if code != 101 or len(blocks) < 2 or blocks.pop().partition("\n")[0] != marker:
        return "unclassified",[]
    failed = []
    for block in blocks:
        func = re.fullmatch(r"`([\w-]+)` has goals that its tactic doesn't prove",block.partition("\n")[0])
        if "stopped at its own limit" in block:
            return "inconclusive",[]
        if not func or func[1] not in NAMES or not re.search(r"^ +goal [^,\n]+, line \d+",block,re.M):
            return "unclassified",[]
        failed.append(func[1])
    return ("all-refused" if sorted(failed)==sorted(NAMES) else "partial"),sorted(failed)


def witness(root, env, fault, logs, name):
    tool = root/"tools/lw_sw_witness"
    (tool/"src").mkdir(parents=True)
    (tool/"proofs").mkdir()
    for f in ("Rattle.json","proofs/Lib.antt"):
        shutil.copy(HERE/f,tool/f)
    source = (HERE/"repeat_hits.rt").read_text()
    if source.count(TARGET) != 1:
        raise ValueError("unexpected witness")
    modified = source.replace(TARGET,CHOOSE)
    (tool/"src/main.rt").write_text(modified)
    result = subprocess.run(["cargo-rattle","run"],cwd=tool,text=True,env=env,
                            capture_output=True,timeout=900)
    (logs/f"{name}.out").write_text(result.stdout)
    (logs/f"{name}.err").write_text(result.stderr)
    expected = ["mode readback" if fault and f == 0 and m == 415 else "" for _,f,m,_,_ in hits.ROWS]
    hits.validate(result,expected)
    return dict(witness=sha256(modified.encode()).hexdigest(),rows=len(expected),
                changed=sum(bool(r) for r in expected),output=sha256(result.stdout.encode()).hexdigest())


def run(args, fault, source):
    name = "cleared" if fault else "baseline"
    with TemporaryDirectory(prefix="mi-projection-") as tmp:
        root = Path(tmp)
        crates = root/"crates"
        shutil.copytree(args.crates,crates,ignore=shutil.ignore_patterns("target"))
        if panel.tree_hash(crates) != source:
            raise ValueError("source changed")
        lib = crates/"n64/src/lib.rt"
        lib.write_text(wrappers(lib.read_text(),fault))
        tree = panel.tree_hash(crates)
        env = dict(os.environ,ANTT_CACHE_DIR=str(root/"fresh"),RAYON_NUM_THREADS=str(args.jobs))
        result = subprocess.run(["cargo-rattle","prove","-j",str(args.jobs),"--no-unfold","--no-cache"],
                                text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                cwd=crates/"n64",env=env,timeout=2400)
        (args.logs/f"{name}.log").write_text(result.stdout)
        (args.logs/f"{name}.rc").write_text(str(result.returncode))
        verdict,failed = classify(result.returncode,result.stdout)
        row = dict(case=name,tree=tree,verdict=verdict,failed=failed)
        row.update(witness(root,env,fault,args.logs,name))
        return row


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--crates",type=Path,required=True)
    parser.add_argument("--logs",type=Path,required=True)
    parser.add_argument("--jobs",type=int,default=4)
    parser.add_argument("--workers",type=int,default=2)
    args = parser.parse_args()
    if min(args.jobs,args.workers) <= 0:
        parser.error("positive jobs and workers required")
    if sha256((HERE/"repeat_projection_plan.md").read_bytes()).hexdigest()!=PLAN:
        raise ValueError("changed plan")
    source = panel.tree_hash(args.crates)
    args.logs.mkdir(parents=True,exist_ok=False)
    with ThreadPoolExecutor(args.workers) as pool:
        futures = [pool.submit(run,args,f,source) for f in (False,True)]
        cases = [future.result() for future in futures]
    print(json.dumps(dict(tree=source,plan=PLAN,cases=cases),indent=2))


if __name__ == "__main__":
    main()
