"""Materialize one MB116 diagnostic switching refresh after the second phase wait."""
from argparse import ArgumentParser
from pathlib import Path
import subprocess

from schedule import PIPE, prepare, variant

HERE = Path(__file__).resolve().parent
RUNNER = "tools/nemu64_runner/src/main.rt"


def replace(text, old, new, n=1):
    if text.count(old) != n:
        raise ValueError("unexpected template")
    return text.replace(old, new)


def split(src, before):
    src = replace(src, "pub ev_idx: u8,", """pub ev_idx: u8,
    pub early: bool,
    pub next_early: bool,""")
    src = replace(src, "ev_idx: 0,", f"""ev_idx: 0,
            early: {before},
            next_early: {before},""")
    src = replace(src, "SERVICE_REFRESH && ev_idx == 11",
                  "SERVICE_REFRESH && ev_idx == (if n64.rdram_timing.early { 11 } else { 0 })")
    return replace(src, "n64.rdram_timing.ev_idx = 11;", """n64.rdram_timing.early = n64.rdram_timing.next_early;
        n64.rdram_timing.ev_idx = if n64.rdram_timing.early { 11 } else { 0 };""", 3)


def materialize(out, before, after):
    prepare(out)
    for patch in ("line-refresh", "position-trace", "refresh-trace"):
        subprocess.run(["git", "apply", HERE/(patch+".patch")], cwd=out, check=True)
    pipeline = out/PIPE
    src = variant(pipeline.read_text(), "MB11", 6)
    pipeline.write_text(split(src, before))
    runner = out/RUNNER
    runner.write_text(replace(runner.read_text(), "    n.step();\n    let next =",
        f"""    if marker && pc == 0x8000_0c40 {{
        n.rdram_timing.next_early = {after};
    }}
    n.step();
    let next ="""))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for field in ("before", "after"):
        parser.add_argument(field, choices=("true", "false"))
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    materialize(args.out, args.before, args.after)
