"""Reapply mask faults with explicit specialization proofs on both trees."""
from argparse import ArgumentParser
from pathlib import Path
import json
import re

from prove_repeat_lw import MASKED, PRESERVED, materialize, tree_digest
from check_mask_forwarding import statement
import mask_projection as trial


ONLY = ("grind only (at_set_same, at_set_other, elements, lengths, known.if-len, "
        "known.end-n, known.len.ensures.value, done, fixed)")


def install(tree,limited=True):
    trial.install(tree,"masks")
    proof = tree/"n64/proofs/Lib.antt"
    original = proof.read_text()
    additions = []
    for name,i in zip(trial.MASKS,(5,9,13),strict=True):
        term = statement(original,name,i).replace("    known.step.","    let done = known.step.")
        tactic = ONLY if limited else "grind (default_tactic, done, fixed)"
        additions.append(term.rstrip()+" in\n    "+tactic+"\n")
    proof.write_text(original+"".join(additions))


def check_refusal(code,output,source):
    blocks = re.split(r"^error: ",output,flags=re.M)[1:]
    if code!=101 or len(blocks)!=4:
        raise ValueError("expected three separate slot refusals and final status")
    if blocks.pop().splitlines()[0]!="the theorem of `rattlen64_n64` failed, so nothing is proved":
        raise ValueError("missing N64 status")
    targets = [i for i,line in enumerate(source.splitlines(),1) if line.strip()==ONLY]
    if len(targets)!=3:
        raise ValueError("missing tactic calls")
    found = []
    for block in blocks:
        where = re.findall(r"^ +--> proofs/Lib\.antt:(\d+):5$",block,re.M)
        if (len(where)!=1 or "stopped at its own limit" in block or "`grind` found no proof." not in block
                or ONLY not in block or "written_mask" not in block):
            raise ValueError("unknown failure or limit")
        found.append(int(where[0]))
    if sorted(found)!=targets:
        raise ValueError("unexpected failing lines")
    return targets


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("--earlier",action="store_true")
    args = parser.parse_args()
    result = {}
    for label,version in (("before",PRESERVED),("after",MASKED)):
        tree = materialize(args.work/label,version)
        install(tree,not args.earlier)
        result[label] = tree_digest(tree)
    print(json.dumps(result,indent=2))


if __name__ == "__main__":
    main()
