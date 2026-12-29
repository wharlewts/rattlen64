"""Proof refusals for the optional DP admission and retirement contracts."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import re

import dp_device_contracts as runner

HERE = Path(__file__).resolve().parent
TREE = "dbe2048d62f5cc0b28562a5e23dce3d3c50d5ffe299026e5e4d432f0ec29e517"
FAULTS = {
    "wrong-head": ("retire_sync","let full = (n64.dp_bits & 1) != 0;",
                   "let full = (n64.dp_bits & 2) != 0;"),
    "skip-command": ("retire_sync","n64.dp_bits >>= 1;","n64.dp_bits >>= 2;"),
    "double-age": ("retire_sync","n64.dp_age = n64.dp_age.wrapping_add(1);",
                   "n64.dp_age = n64.dp_age.wrapping_add(2);"),
    "exceed-capacity": ("fetch_sync","if prior > CAPACITY.wrapping_sub(batch) { return; }",
                        "if prior > CAPACITY { return; }"),
    "reuse-slot": ("tick_rdp","let prior = n64.dp_depth;\n    retire_sync(n64);",
                   "retire_sync(n64);\n    let prior = n64.dp_depth;"),
}


@contextmanager
def configured():
    """Reuse the separate-workspace verifier with this panel's inventory."""
    before = runner.TREE,runner.FAULTS
    try:
        runner.TREE,runner.FAULTS = TREE,FAULTS
        yield
    finally:
        runner.TREE,runner.FAULTS = before


def executable(source):
    """Erase only the contract forms used by this overlay."""
    source = re.sub(r"(?m)^ghost \{ from Prim.Native.Nat use bit_and, bit_or \};\n", "", source)
    source = re.sub(r"\s+ensures\s*\{[^{}]*\}(?=\s)", "", source)
    return re.sub(r"\s+", " ", source).strip()


def compare(before, after):
    if runner.tree_hash(after)!=TREE:
        raise ValueError("wrong queue overlay")
    def files(root):
        return {p.relative_to(root):p.read_bytes() for p in root.rglob("*")
                if p.is_file() and "target" not in p.parts}
    old,new = files(before),files(after)
    changes = {p.as_posix() for p in old if old[p]!=new.get(p)}
    if old.keys()!=new.keys() or changes!={"n64/src/lib.rt","n64/src/rdp_ops.rt","n64/proofs/Invariants.antt"}:
        raise ValueError("unexpected sources")
    for name in changes:
        path = Path(name)
        if path.suffix==".antt":
            continue
        if executable(old[path].decode())!=executable(new[path].decode()):
            raise ValueError("noncontract change")
    source = (after/runner.FILE).read_text()
    with configured():
        hashes = {name:sha256(runner.mutate(source,name).encode()).hexdigest() for name in FAULTS}
    if len(set(hashes.values()))!=len(FAULTS):
        raise ValueError("mutants collide")
    return hashes


if __name__=="__main__":
    with configured():
        runner.main()
