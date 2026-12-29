"""Exercise hit accounting guarantees with independently classified fault builds."""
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

from prove_repeat_hits import tree_hash
import repeat_hit_mask as hit

HERE = Path(__file__).resolve().parent
PLAN = "30ed0b3e6f084b7b0ef0c98c3e9ec029704d2432787ffe07f0fe7c818dc9cfc4"
BEFORE = "d143059bae1f1d5b26a96e8a6a40d25b8271feb71178ef0575be5f901a7e4b86"
AFTER = "249596f47f7bf1b6f98a6e81340e8c0e185a8d3ce1d9b3dda6be9bc6eaddc40f"
FETCH = ("uncached","hit","miss")
COUNTS = [f"count_{op}_{f}" for op in ("lw","sw") for f in FETCH]
MASKS = [f"mask_sw_{f}" for f in FETCH]
TARGETS = {"baseline":[], "counters":COUNTS[1:], "prior":COUNTS[:1], "masks":MASKS}


def specialize(specs, original):
    start = f"abbrev pub {original} :"
    if specs.count(start) != 1:
        raise ValueError(original)
    block = start+specs.split(start)[1].split("\n\n")[0]
    guard = "line_index va < length pre.cache.dcache →"
    if block.count(guard) != 1 or block.count(original) != 2:
        raise ValueError("unexpected hit clause")
    return block.replace(original,"slot_"+original).replace(guard, "line_index va ≡ 127 → "+guard)


def install(crates, variant):
    lib = crates/"n64/src/lib.rt"
    specs = crates/"n64/specs/Lib.antt"
    source,definitions = lib.read_text(),specs.read_text()
    imports = ""
    for name in COUNTS+MASKS:
        kind,op,f = name.split("_")
        spec = f"step_{op}_fetch_{f}_data_hit"
        if kind == "mask":
            definitions += "\n"+specialize(definitions,spec)+"\n"
            spec = "slot_"+spec
            imports += "ghost { from Rattle.rattlen64_n64.specs use "+spec+" };\n"
        source += f"\npub fn {name}(n: &mut N64)\n    ensures {{ {spec} n.old n.new }}\n{{\n    n.step();\n"
        if name in TARGETS[variant]:
            source += ("    if 127 < n.cache.dcache.len() { n.cache.dcache[127].written_mask = 0; }\n"
                       if kind == "mask" else "    n.cache.fill_count = n.cache.fill_count ^ 1;\n")
        source += "}\n"
    lib.write_text(source.replace("#![total]\n","#![total]\n"+imports))
    specs.write_text(definitions)


def dispatch(names):
    arms = [f"rattlen64_n64::{name}(&mut n);" for name in names]
    return f"if fetch == 0 {{ {arms[0]} }} else if fetch == 1 {{ {arms[1]} }} else {{ {arms[2]} }}"


def witness_source(variant):
    source = (HERE/"repeat_hit_mask.rt").read_text()
    old = "    n.step();\n    let cpu ="
    sw = MASKS if variant == "masks" else COUNTS[3:]
    new = "    if store { "+dispatch(sw)+" } else { "+dispatch(COUNTS[:3])+" }\n    let cpu ="
    if source.count(old) != 1:
        raise ValueError("unexpected witness")
    return source.replace(old,new)


def expected(variant):
    for line in hit.expected():
        fields = line.split()
        f = FETCH[int(fields[1])]
        sw = fields[0] == "evict" or fields[6] == "true"
        name = f"count_{'sw' if sw else 'lw'}_{f}"
        if name in TARGETS[variant]:
            line = line.replace("count true","count false").replace("original true","original false")
        if variant == "masks" and sw:
            line = line.replace("line true","line false").replace("provenance true","provenance false")
        yield line


def classify(variant, code, text):
    errors = re.split(r"^error: ",text,flags=re.M)[1:]
    if not code and not errors and re.search(r"^ +Proved .*`rattlen64_n64` \(",text,re.M):
        return "proved",[]
    marker = "the theorem of `rattlen64_n64` failed, so nothing is proved"
    if code != 101 or len(errors) < 2 or errors.pop().partition("\n")[0] != marker:
        return "unclassified",[]
    failed = []
    for block in errors:
        fn = re.fullmatch(r"`([\w-]+)` has goals that its tactic doesn't prove",block.partition("\n")[0])
        if "stopped at its own limit" in block:
            return "inconclusive",[]
        if not fn or fn[1] not in COUNTS+MASKS or not re.search(r"^ +goal [^,\n]+, line \d+",block,re.M):
            return "unclassified",[]
        failed.append(fn[1])
    return ("all-refused" if sorted(failed)==sorted(TARGETS[variant]) else "partial"),sorted(failed)


def witness(root, env, variant, logs):
    tool = root/"tools/lw_sw_witness"
    (tool/"src").mkdir(parents=True)
    (tool/"proofs").mkdir()
    shutil.copy(HERE/"proofs/Lib.antt",tool/"proofs")
    manifest = json.loads((HERE/"Rattle.json").read_text())
    manifest["crates"]["lw_sw_witness"]["deps"].append("rattlen64_cache")
    (tool/"Rattle.json").write_text(json.dumps(manifest,indent=2))
    source = witness_source(variant)
    (tool/"src/main.rt").write_text(source)
    result = subprocess.run(["cargo-rattle","run"],cwd=tool,text=True,env=env,
                            capture_output=True,timeout=900)
    (logs/f"{variant}.out").write_text(result.stdout)
    (logs/f"{variant}.err").write_text(result.stderr)
    if result.returncode:
        raise ValueError(f"{variant}: witness execution failed")
    altered = 0
    for want,got in zip(expected(variant),result.stdout.splitlines(),strict=True):
        if want != got:
            raise ValueError(f"{variant}: expected {want!r}, observed {got!r}")
        if got.startswith("hit ") and " false" in got.split(" pre ")[1]:
            altered += 1
    return dict(witness=sha256(source.encode()).hexdigest(),hits=192,changed_hits=altered,
                output=sha256(result.stdout.encode()).hexdigest())


def run(args, name, source):
    with TemporaryDirectory(prefix="mask-projection-") as tmp:
        root = Path(tmp)
        crates = root/"crates"
        shutil.copytree(args.crates,crates,ignore=shutil.ignore_patterns("target"))
        if tree_hash(crates) != source:
            raise ValueError("input tree changed")
        install(crates,name)
        tree = tree_hash(crates)
        env = dict(os.environ,ANTT_CACHE_DIR=str(root/"fresh"),RAYON_NUM_THREADS=str(args.jobs))
        result = subprocess.run(["cargo-rattle","prove","-j",str(args.jobs),"--no-unfold","--no-cache"],
                                text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                cwd=crates/"n64",env=env,timeout=2400)
        (args.logs/f"{name}.log").write_text(result.stdout)
        (args.logs/f"{name}.rc").write_text(str(result.returncode))
        verdict,failed = classify(name,result.returncode,result.stdout)
        row = dict(case=name,tree=tree,verdict=verdict,failed=failed)
        row.update(witness(root,env,name,args.logs))
        return row


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--crates",type=Path,required=True)
    parser.add_argument("--logs",type=Path,required=True)
    parser.add_argument("--jobs",type=int,default=4)
    parser.add_argument("--workers",type=int,default=1)
    args = parser.parse_args()
    source = tree_hash(args.crates)
    if source not in (BEFORE,AFTER) or sha256((HERE/"mask_projection_plan.md").read_bytes()).hexdigest()!=PLAN:
        raise ValueError("unexpected tree or plan")
    if min(args.jobs,args.workers) <= 0:
        parser.error("positive jobs and workers required")
    args.logs.mkdir(parents=True,exist_ok=False)
    with ThreadPoolExecutor(args.workers) as pool:
        futures = [pool.submit(run,args,name,source) for name in TARGETS]
        cases = [future.result() for future in futures]
    print(json.dumps(dict(tree=source,plan=PLAN,cases=cases),indent=2))


if __name__ == "__main__":
    main()
