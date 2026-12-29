"""Apply the optional six-opcode proof overlay to the pinned hit metadata tree."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import subprocess

from prove_repeat_lw import MASKED, materialize, tree_digest


BASE = "249596f47f7bf1b6f98a6e81340e8c0e185a8d3ce1d9b3dda6be9bc6eaddc40f"
IMM6 = "2b080f8c391def7591905109d055d2e841a76336ad0c648030c664da8b758be2"
OVERLAY = "7724225ea911abf2e88abdc42c84aa16b3eaab6de76e1454672cdf8ed45b51d5"


def imm6_tree(work):
    """Materialize a fresh MASKED tree and apply only the immediate instruction overlay."""
    tree = materialize(work,MASKED)
    if tree_digest(tree)!=BASE:
        raise ValueError("unexpected hit metadata source")
    patch = Path(__file__).with_name("imm6.patch").read_bytes()
    if sha256(patch).hexdigest()!=OVERLAY:
        raise ValueError("immediate overlay changed")
    subprocess.run(["git","apply","--no-index"],input=patch,cwd=tree.parent,check=True)
    if tree_digest(tree)!=IMM6:
        raise ValueError("unexpected immediate candidate")
    return tree


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    print(tree_digest(imm6_tree(parser.parse_args().work)))
