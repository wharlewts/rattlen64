"""Build a baseline and observer from clean copies, leaving the source tree intact."""

import argparse
import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def instrument(text):
    edits = [
        (
            "fn execute(n64: &mut N64,",
            (HERE / "observer.rt.inc").read_text()
            + "\n#[unconfined]\nfn execute(n64: &mut N64, control: u32,",
        ),
        (
            "    let mut steps_run: usize = 0;",
            """    let mut comparisons = 0u32;
    let mut bad = 0u32;
    let mut steps_run: usize = 0;""",
        ),
        (
            "        n64.step();",
            """        let pc = n64.cpu.pc as u32;
        n64.step();
        if pc >= 0x8000_1350 && pc <= 0x8000_1448 {
            observe(n64, pc, control, steps_run.wrapping_add(1), comparisons, &mut bad);
            if pc == 0x8000_143C { comparisons = comparisons.wrapping_add(1); }
        }""",
        ),
        (
            'if flag == "--pipeline" && !pipeline {',
            """if idx == 6 && (flag == "--before" || flag == "--after") {
            // Observer-only option in position six.
        } else if flag == "--pipeline" && !pipeline {""",
        ),
        (
            "    let (steps_run, halt_reason) = execute(&mut n64, max_cycles, field);",
            """    let control = if args.len() > 6 && args[6] == "--before" { 1u32 }
        else if args.len() > 6 && args[6] == "--after" { 2u32 } else { 0u32 };
    let (steps_run, halt_reason) = execute(&mut n64, control, max_cycles, field);""",
        ),
    ]
    for old, new in edits:
        if text.count(old) != 1:
            raise ValueError("runner changed: " + old)
        text = text.replace(old, new)
    return text


def build(output):
    output.mkdir()
    with tempfile.TemporaryDirectory() as name:
        tmp = Path(name)
        for tree in ("crates", "tools/rom_runner"):
            shutil.copytree(
                ROOT / tree,
                tmp / tree,
                ignore=shutil.ignore_patterns("target", "__pycache__"),
            )
        runner = tmp / "tools/rom_runner"
        path = runner / "src/main.rt"
        for variant in ("base", "trace"):
            if variant == "trace":
                path.write_text(instrument(path.read_text()))
            subprocess.run(
                ["cargo-rattle", "build", "--release"], cwd=runner, check=True
            )
            binary = output / variant
            shutil.copyfile(runner / "target/release/rom_runner", binary)
            binary.chmod(0o700)
            print(variant, hashlib.sha256(binary.read_bytes()).hexdigest(), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)
