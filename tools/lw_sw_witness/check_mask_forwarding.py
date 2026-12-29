"""Specialize the three baseline SW contracts by direct application."""
from argparse import ArgumentParser
from pathlib import Path
import json

from prove_repeat_lw import MASKED, PRESERVED, materialize, tree_digest
import mask_projection as trial


def statement(original,name,index):
    anchor = f"impl-N64-step-returns-clause-unnamed-{index} known =\n    λ "
    if original.count(anchor)!=1:
        raise ValueError("missing source proof")
    binders = original.split(anchor)[1].split(".\n")[0]
    if binders.count("wram present")!=1:
        raise ValueError("missing line premise")
    extra = binders.replace("wram present","wram fixed present")
    return f"""
pub {name}-returns {{𝓁}} : needs.{name}-returns-goal {{𝓁}}
{name}-returns known =
    λ {extra}.
    known.step.ensures.unnamed-{index} {binders}
"""


def install(tree):
    trial.install(tree,"baseline")
    proof = tree/"n64/proofs/Lib.antt"
    original = proof.read_text()
    additions = [statement(original,name,i) for name,i in zip(trial.MASKS,(5,9,13),strict=True)]
    proof.write_text(original+"".join(additions))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    args = parser.parse_args()
    result = {}
    for label,version in (("before",PRESERVED),("after",MASKED)):
        tree = materialize(args.work/label,version)
        install(tree)
        result[label] = tree_digest(tree)
    print(json.dumps(result,indent=2))


if __name__ == "__main__":
    main()
