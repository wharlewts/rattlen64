"""Classify directed proof failures for a non-eviction witness on isolated trees."""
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

import repeat_hits as h

STEP = """        exec_word(self, word, cur_pc, was_ds);
        step_rsp_n64(self);
        tick_timers(self);
        self.cpu.gpr[0] = 0;"""
STATES = {"step-hit":"line.valid && line.tag == 3",
          "step-clean":"line.valid && !line.dirty && line.tag != 3",
          "step-invalid":"!line.valid"}
TARGETS = {"consume-hit":"mem-prepare_dcache_access", "lose-dirty":"mem-vi_read_u32",
           "drop-mask":"mem-vi_write_u32", "skip-clean":"mem-prepare_dcache_access",
           "accept-invalid":"mem-prepare_dcache_access", "skip-zero":"mem-exec_aligned_load"}
NAMES = ["baseline",*STATES,*h.FAULTS]


def step_change(test):
    # Single concrete LW in the witness. The extra selection is computed
    # before the operation and the fault applied only at its completion.
    return """        let zap = if word == 0x8D28_3688 && self.cpu.gpr[9] == 0xFFFF_FFFF_8000_0000
            && 360 < self.cache.dcache.len() {
            let line = self.cache.dcache[360];
            """+test+"""
        } else { false };
"""+STEP+"""
        self.bus.mi.mode &= !((zap as u32) << 7);"""


def edit(name):
    if name in STATES:
        errors = h.affected(lambda k,m,s,z: m == 0x19F and not s and not z and
                            {"step-hit":k < 2,"step-clean":k == 2,"step-invalid":k >= 3}[name],
                            "mode readback")
        return "n64/src/lib.rt",STEP,step_change(STATES[name]),errors
    file,old,new,errors = h.FAULTS[name]
    if h.INDEX in new:
        head,tail = new.split(h.INDEX)
        stop = "        dcache_" if "        dcache_" in tail else None
        before,sep,after = tail.partition(stop)
        new = (head+h.INDEX+"        if idx < n64.cache.dcache.len() {\n"+
               before+"        }\n"+sep+after)
    return file,old,new,errors


def mutate(crates, name):
    if name == "baseline":
        return []
    file,old,new,errors = edit(name)
    path = crates/file
    text = path.read_text()
    if text.count(old) != 1 or old == new:
        raise ValueError(f"{name}: expected one distinct edit")
    path.write_text(text.replace(old,new))
    return errors


def tree_hash(crates):
    digest = sha256()
    for manifest in sorted(crates.glob("*/Rattle.json")):
        if manifest.parent.name == "loader_protocol":
            continue
        for path in sorted(manifest.parent.rglob("*")):
            rel = path.relative_to(crates)
            if "target" not in rel.parts and path.is_file():
                digest.update(rel.as_posix().encode()+b"\0")
                digest.update(sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def classify(name, code, output, proof):
    blocks = re.split(r"^error: ",output,flags=re.M)[1:]
    if not code and not blocks and re.search(r"^ +Proved .*`rattlen64_n64` \(",output,re.M):
        return dict(verdict="proved" if name == "baseline" else "survived")
    marker = "the theorem of `rattlen64_n64` failed, so nothing is proved"
    if code != 101 or len(blocks) < 2 or blocks.pop().partition("\n")[0] != marker:
        return dict(verdict="unclassified")
    failed,limits = [],[]
    for block in blocks:
        header = block.partition("\n")[0]
        function = re.fullmatch(r"`([\w-]+)` has goals that its tactic doesn't prove",header)
        location = re.search(r"^ +--> proofs/Lib\.antt:(\d+):\d+$",block,re.M)
        if function and re.search(r"^ +goal [^,\n]+, line \d+",block,re.M):
            if "stopped at its own limit" in block:
                limits.append(function[1])
            else:
                failed.append(function[1])
        elif location:
            line = int(location[1])
            labels = re.findall(r"^pub ([\w-]+) ", "\n".join(proof.splitlines()[:line]),re.M)
            if not labels or line > len(proof.splitlines()):
                return dict(verdict="unclassified")
            if "stopped at its own limit" in block:
                limits.append(labels[-1])
            elif header.endswith("`grind` found no proof."):
                failed.append(labels[-1])
            else:
                return dict(verdict="unclassified")
        else:
            return dict(verdict="unclassified")
    target = TARGETS.get(name,"impl-N64-step")
    direct = [f for f in failed if f == target or f.startswith(target+"-returns-")]
    if name in STATES:
        clauses = (4,8,12) if name == "step-hit" else (14,17,18)
        direct = [f for f in direct if any(f.endswith(f"-unnamed-{i}") for i in clauses)]
    label = ("inconclusive" if limits else "outside-target" if not direct else
             "mixed" if len(direct) != len(failed) else "target-refusal")
    return dict(verdict=label,failed=sorted(set(failed)),limits=sorted(set(limits)))


HERE = Path(__file__).resolve().parent


def witness(root, env, expected, logs, name):
    tool = root/"tools/lw_sw_witness"
    (tool/"src").mkdir(parents=True)
    (tool/"proofs").mkdir()
    for f in ("Rattle.json","proofs/Lib.antt"):
        shutil.copy(HERE/f,tool/f)
    shutil.copy(HERE/"repeat_hits.rt",tool/"src/main.rt")
    result = subprocess.run(["cargo-rattle","run"],cwd=tool,text=True,env=env,
                            capture_output=True,timeout=900)
    (logs/f"{name}.out").write_text(result.stdout)
    (logs/f"{name}.err").write_text(result.stderr)
    h.validate(result,expected)
    return dict(rows=len(h.ROWS),changed=sum(bool(r) for r in expected),
                output_sha256=sha256(result.stdout.encode()).hexdigest())


def run(args, name, source):
    with TemporaryDirectory(prefix="mi-control-") as tmp:
        root = Path(tmp)
        crates = root/"crates"
        shutil.copytree(args.crates,crates,ignore=shutil.ignore_patterns("target"))
        if tree_hash(crates) != source:
            raise ValueError("input tree changed")
        expected = mutate(crates,name)
        env = dict(os.environ,ANTT_CACHE_DIR=str(root/"fresh"),RAYON_NUM_THREADS=str(args.jobs))
        row = dict(case=name,tree=tree_hash(crates))
        result = subprocess.run(["cargo-rattle","prove","-j",str(args.jobs),"--no-unfold","--no-cache"],
                                text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                cwd=crates/"n64",env=env,timeout=2400)
        (args.logs/f"{name}.log").write_text(result.stdout)
        (args.logs/f"{name}.rc").write_text(str(result.returncode))
        row.update(classify(name,result.returncode,result.stdout,(crates/"n64/proofs/Lib.antt").read_text()))
        row.update(witness(root,env,expected,args.logs,name))
        return row


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--crates",type=Path,required=True)
    parser.add_argument("--logs",type=Path,required=True)
    parser.add_argument("--jobs",type=int,default=4)
    parser.add_argument("--workers",type=int,default=1)
    args = parser.parse_args()
    if min(args.jobs,args.workers) <= 0:
        parser.error("positive jobs and workers required")
    source = tree_hash(args.crates)
    args.logs.mkdir(parents=True,exist_ok=False)
    with ThreadPoolExecutor(args.workers) as pool:
        futures = [pool.submit(run,args,name,source) for name in NAMES]
        cases = [future.result() for future in futures]
    if cases[0]["verdict"] != "proved":
        raise ValueError("baseline did not prove")
    print(json.dumps(dict(tree=source,witness_sha256=sha256((HERE/"repeat_hits.rt").read_bytes()).hexdigest(),
                          cases=cases),indent=2))


if __name__ == "__main__":
    main()
