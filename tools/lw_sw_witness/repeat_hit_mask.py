"""Run equal-value store provenance and counter checks in a private build."""
from argparse import ArgumentParser
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from prove_repeat_hits import tree_hash

HERE = Path(__file__).resolve().parent
ROWS = list(product(range(3),range(4),*[("false","true")]*4))


def expected():
    for f,l,d,z,a,s in ROWS:
        key = f"{f} {l} {d} {z} {a}"
        yield f"hit {key} {s} pre true cpu true bytes true line true count true provenance true"
        if s == "true":
            yield f"evict {key} matched true flipped true original true changed true"


def validate(result):
    if result.returncode:
        raise RuntimeError(result.stderr[-4000:])
    for want,got in zip(expected(),result.stdout.splitlines(),strict=True):
        if want != got:
            raise ValueError(f"got {got!r}, expected {want!r}")
    return dict(hits=192,paired_evictions=96,output_sha256=sha256(result.stdout.encode()).hexdigest())


def run(source):
    with TemporaryDirectory(prefix="mask-hit-") as tmp:
        root = Path(tmp)
        crates = root/"crates"
        shutil.copytree(source,crates,ignore=shutil.ignore_patterns("target"))
        tool = root/"tools/lw_sw_witness"
        (tool/"src").mkdir(parents=True)
        (tool/"proofs").mkdir()
        shutil.copy(HERE/"proofs/Lib.antt",tool/"proofs")
        manifest = json.loads((HERE/"Rattle.json").read_text())
        manifest["crates"]["lw_sw_witness"]["deps"].append("rattlen64_cache")
        (tool/"Rattle.json").write_text(json.dumps(manifest,indent=2))
        witness = (HERE/"repeat_hit_mask.rt").read_bytes()
        (tool/"src/main.rt").write_bytes(witness)
        report = dict(tree=tree_hash(crates),witness_sha256=sha256(witness).hexdigest())
        result = subprocess.run(["cargo-rattle","run"],cwd=tool,text=True,capture_output=True,timeout=900)
        report.update(validate(result))
        return report


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--crates",type=Path,required=True)
    print(json.dumps(run(parser.parse_args().crates),indent=2))
