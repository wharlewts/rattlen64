"""Cross-check paired guarded mutants and report only clean before/after transitions."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

import prove_repeat_hits as proof

HERE = Path(__file__).resolve().parent
OUTCOMES = {"survived","target-refusal","mixed","outside-target","inconclusive","unclassified"}


def expected_lines(recorded, name):
    if name not in proof.STATES:
        return next(r["output"] for r in recorded["cases"] if r["case"] == name)
    baseline = recorded["cases"][0]["output"]
    rows = []
    for line in baseline:
        _,k,_,sw,zero,mode = line.split()[:6]
        enabled = sw == zero == "false" and mode == "415"
        selected = {"step-hit":k in ("0","1"), "step-clean":k == "2",
                    "step-invalid":k in ("3","4","5")}[name]
        if enabled and selected:
            line = line.replace("mode true readback true","mode false readback false")
        rows.append(line)
    return rows


def validate(report, recorded):
    if report["witness_sha256"] != sha256((HERE/"repeat_hits.rt").read_bytes()).hexdigest():
        raise ValueError("different witness")
    if len({row["tree"] for row in report["cases"]}) != len(proof.NAMES):
        raise ValueError("duplicated source tree")
    for row,n in zip(report["cases"],proof.NAMES,strict=True):
        expected = expected_lines(recorded,n)
        digest = sha256(("\n".join(expected)+"\n").encode()).hexdigest()
        baseline = recorded["cases"][0]["output"]
        changes = sum(a != b for a,b in zip(expected,baseline,strict=True))
        if row["case"] != n or row["rows"] != 144 or row["changed"] != changes or row["output_sha256"] != digest:
            raise ValueError(f"{n} does not reproduce the expected behavior")
        if n == "baseline":
            if row["verdict"] != "proved" or row["tree"] != report["tree"]:
                raise ValueError("baseline mismatch")
        elif row["verdict"] not in OUTCOMES:
            raise ValueError("unknown verdict")
        if row["verdict"] == "target-refusal" and (not row["failed"] or row["limits"]):
            raise ValueError("unsupported target verdict")


def sources(report, crates):
    if proof.tree_hash(crates) != report["tree"]:
        raise ValueError("baseline source changed")
    for row in report["cases"]:
        with TemporaryDirectory(prefix="mi-review-") as folder:
            duplicate = Path(folder)/"crates"
            shutil.copytree(crates,duplicate,ignore=shutil.ignore_patterns("target"))
            proof.mutate(duplicate,row["case"])
            if proof.tree_hash(duplicate) != row["tree"]:
                raise ValueError(f"source mismatch for {row['case']}")


def compare(before, after):
    recorded = json.loads((HERE/"repeat_hits-results.json").read_text())
    validate(before,recorded)
    validate(after,recorded)
    if before["tree"] != recorded["tree"] or after["tree"] == before["tree"]:
        raise ValueError("expected original and strengthened sources")
    pairs = {}
    for a,b in zip(before["cases"][1:],after["cases"][1:],strict=True):
        pair = a["verdict"],b["verdict"]
        verdict = {("survived","target-refusal"):"new refusal",
                   ("target-refusal","target-refusal"):"existing refusal",
                   ("survived","survived"):"survived both"}.get(pair,"review")
        pairs[a["case"]] = verdict
    return pairs


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("before",type=Path)
    parser.add_argument("after",type=Path)
    parser.add_argument("--sources",type=Path,nargs=2)
    args = parser.parse_args()
    reports = [json.loads(f.read_text()) for f in (args.before,args.after)]
    if args.sources:
        for result,tree in zip(reports,args.sources,strict=True):
            sources(result,tree)
    print(json.dumps(compare(*reports),indent=2))
