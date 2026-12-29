"""Check the runtime and exact proof locations for two six-opcode builds."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json
import re

import imm6_projection as panel
from prove_repeat_lw import tree_digest


def classification(code,log,source):
    blocks = re.split(r"^error: ",log,flags=re.M)[1:]
    if code==0 and not blocks and re.search(r"^ +Proved .*\x60rattlen64_n64\x60 \(",log,re.M):
        return "proved",[]
    if code!=101 or len(blocks)<2:
        raise ValueError("unrecognized process status")
    end = "the theorem of `rattlen64_n64` failed, so nothing is proved"
    if blocks.pop().splitlines()[0]!=end:
        raise ValueError("missing N64 theorem failure")
    names = {}
    wrapper = None
    for i,line in enumerate(source.splitlines(),1):
        match = re.fullmatch(r"check_(\w+)-returns known =",line)
        if match:
            wrapper = match[1]
        if wrapper and line.strip()=="grind (default_tactic, opcode, target, got)":
            names[i] = wrapper
            wrapper = None
    if sorted(names.values())!=sorted(panel.OPS):
        raise ValueError("wrong set of proof targets")
    failed = []
    for block in blocks:
        where = re.findall(r"^ +--> proofs/Lib\.antt:(\d+):\d+$",block,re.M)
        if "stopped at its own limit" in block:
            raise ValueError("resource limit")
        if len(where)!=1 or not block.splitlines()[0].endswith("`grind` found no proof."):
            raise ValueError("unexpected failure")
        if int(where[0]) not in names:
            raise ValueError("off-target refusal")
        failed.append(names[int(where[0])])
    if sorted(failed)!=sorted(panel.OPS):
        raise ValueError("missing or repeated refusal")
    return "all-refused",sorted(failed)


def check(folder,fault,code,log,data):
    proof = folder/"crates/n64/proofs/Lib.antt"
    witness = folder/"tools/lw_sw_witness/src/main.rt"
    if witness.read_text()!=panel.dispatch():
        raise ValueError("unexpected witness")
    rows = list(panel.expected(fault))
    if data!=("\n".join(rows)+"\n").encode():
        raise ValueError("unexpected rows")
    changed = sum(x!=y for x,y in zip(rows,panel.expected(False),strict=True))
    verdict,names = classification(code,log,proof.read_text())
    if verdict!=("all-refused" if fault else "proved"):
        raise ValueError("unexpected verdict")
    return dict(tree=tree_digest(folder/"crates"),output=sha256(data).hexdigest(),
                witness=sha256(witness.read_bytes()).hexdigest(),rows=len(rows),changed=changed,
                verdict=verdict,failed=names)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    args = parser.parse_args()
    result = {}
    for name in ("baseline","fault"):
        root = args.work/name
        result[name] = check(root,name=="fault",int((root/"proof.rc").read_text()),
                             (root/"proof.log").read_text(),(root/"witness.out").read_bytes())
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
