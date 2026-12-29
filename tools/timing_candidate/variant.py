"""Prepare an unproved diagnostic variant in a new directory, never in place."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "b572e16"
EXPECTED = "cc97f4c0da10ac86c60e3a1fac09fd2e059f3a758b896d534d318d778eb7d6eb"
HUNKS = {"mem.rt": "MSSLLLLLLS", "pipeline.rt": "BB", "write_buf.rt": "FW",
         "ai.rt": "AA", "rdp_ops.rt": "DDD", "lib.rt": "-"}


def reverse_edits(variant):
    active = variant.replace("R", "MWB")
    patch = (HERE / "edits.patch").read_text()
    found = set()
    for part in re.split(r"(?m)(?=^diff --git )", patch):
        if not part:
            continue
        head, *pieces = re.split(r"(?m)(?=^@@ -)", part)
        name = Path(head.split()[2]).name
        if name in found:
            raise ValueError("duplicate file")
        found.add(name)
        selected = [text for key, text in zip(HUNKS[name], pieces, strict=True) if key not in active]
        if selected:
            yield head + "".join(selected)
    if found != HUNKS.keys():
        raise ValueError("missing file")


def prepare(variant, out, phase=0):
    original = subprocess.check_output(
        ["git", "show", BASE + ":tools/timing_candidate/tandem.patch"], cwd=ROOT)
    if sha256(original).hexdigest() != EXPECTED:
        raise ValueError("historical source mismatch")
    out.mkdir()
    with tempfile.TemporaryFile() as data:
        subprocess.run(["git", "archive", BASE, "crates", "tools/nemu64_runner",
                        "tools/external_suites/warm-entry.patch"], cwd=ROOT, stdout=data, check=True)
        data.seek(0)
        subprocess.run(["tar", "xf", "-"], cwd=out, stdin=data, check=True)
    subprocess.run(["git", "apply", "--include=crates/*"], cwd=out, input=original, check=True)
    undo = "".join(reverse_edits(variant)).encode()
    subprocess.run(["git", "apply", "-R"], cwd=out, input=undo, check=True)
    subprocess.run(["git", "apply", "tools/external_suites/warm-entry.patch"], cwd=out, check=True)

    pipeline = out / "crates/n64/src/pipeline.rt"
    source = pipeline.read_text()
    if source.count("tick_562: 0,") != 1:
        raise ValueError("unexpected phase initializer")
    pipeline.write_text(source.replace("tick_562: 0,", f"tick_562: {phase},"))


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("variant", choices=sorted(json.loads((HERE / "read-order.json").read_bytes())))
    cli.add_argument("out", type=Path)
    cli.add_argument("--phase", type=int, choices=(0, 3, 6), default=0)
    args = cli.parse_args()
    prepare(args.variant, args.out.resolve(), args.phase)
