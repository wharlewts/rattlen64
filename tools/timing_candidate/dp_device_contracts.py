"""Prove annotated v2 and require six specific proof refusals in isolated copies."""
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

TREE = "a406540753ded8384623aff834b936d32563dd6e38b3be34f4e0420a865505e1"
FILE = "n64/src/rdp_ops.rt"
MIRROR = "    let st = n64.rdp.read_status();"
REDIRECT = "        n64.rdp_tick_div = 0;\n        if !pending {"
DUPLICATE = "        && align_dp_addr(val) == n64.rdp.end {"
FAULTS = {
    "mirror-rdp": ("sync_rdp_mirrors", MIRROR, MIRROR+"\n    n64.rdp.end = n64.rdp.end ^ 8;"),
    "mirror-age": ("sync_rdp_mirrors", MIRROR, MIRROR+"\n    n64.dp_age = n64.dp_age ^ 1;"),
    "status-activity": ("queue_status", "n64.rdp.pipe_busy = pipe;", "n64.rdp.pipe_busy = !pipe;"),
    "status-bits": ("queue_status", "    n64.rdp.cmd_busy = cmd;",
                    "    n64.rdp.cmd_busy = cmd;\n    n64.dp_bits = n64.dp_bits ^ 1;"),
    "redirect": ("rdp_write_mmio_n64", REDIRECT, REDIRECT.replace("= 0;", "= 1;")),
    "duplicate-end": ("rdp_write_mmio_n64", DUPLICATE, DUPLICATE+"\n        n64.rdp_tick_div = n64.rdp_tick_div ^ 1;"),
}


def tree_hash(crates):
    """Match replay_core.tree_digest without requiring audit tools on the builder."""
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


def mutate(text, name):
    _, old, new = FAULTS[name]
    if text.count(old) != 1 or old == new:
        raise ValueError(f"{name} needs one unique edit")
    return text.replace(old,new)


def verify(name, code, output):
    errors = re.split(r"^error: ",output,flags=re.M)[1:]
    if name == "baseline":
        if code or errors or not re.search(r"^ +Proved .*`rattlen64_n64` \(",output,re.M):
            raise ValueError("baseline did not prove")
        return "rattlen64_n64"
    target = "rdp_ops-"+FAULTS[name][0]
    expect = [f"`{target}` has goals that its tactic doesn't prove",
              "the theorem of `rattlen64_n64` failed, so nothing is proved"]
    if code != 101 or [e.splitlines()[0] for e in errors] != expect:
        raise ValueError(f"unexpected {name} failure")
    if not re.search(r"^ +goal [^,\n]+, line \d+",errors[0],re.M) or "stopped at its own limit" in output:
        raise ValueError(f"{name} lacks a specific unproved goal")
    return target


def run(args, name):
    with TemporaryDirectory(prefix="dp-contract-") as work:
        crates = Path(work)/"crates"
        shutil.copytree(args.crates,crates,ignore=shutil.ignore_patterns("target"))
        if tree_hash(crates) != TREE:
            raise ValueError("unexpected annotated source tree")
        source = crates/FILE
        if name != "baseline":
            source.write_text(mutate(source.read_text(),name))
        digest = sha256(source.read_bytes()).hexdigest()
        env = dict(os.environ,ANTT_CACHE_DIR=str(Path(work)/"fresh"),RAYON_NUM_THREADS=str(args.jobs))
        result = subprocess.run(["cargo-rattle","prove","-j",str(args.jobs),"--no-unfold","--no-cache"],
                                text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                cwd=crates/"n64",env=env,timeout=2400)
        (args.logs/f"{name}.log").write_text(result.stdout)
        (args.logs/f"{name}.rc").write_text(str(result.returncode))
        target = verify(name,result.returncode,result.stdout)
        return dict(case=name,source_sha256=digest,
                    verdict="proved" if name == "baseline" else "killed",target=target)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--crates",type=Path,required=True)
    parser.add_argument("--logs",type=Path,required=True)
    parser.add_argument("--jobs",type=int,default=4)
    parser.add_argument("--workers",type=int,default=1)
    args = parser.parse_args()
    if min(args.jobs,args.workers) <= 0:
        parser.error("positive jobs and workers required")
    if tree_hash(args.crates) != TREE:
        parser.error("supply the annotated second overlay crates")
    args.logs.mkdir(parents=True,exist_ok=False)
    with ThreadPoolExecutor(args.workers) as pool:
        jobs = [pool.submit(run,args,n) for n in ["baseline",*FAULTS]]
        cases = [job.result() for job in jobs]
    print(json.dumps(dict(tree=TREE,cases=cases),indent=2))


if __name__ == "__main__":
    main()
