"""Stage an isolated release runner for a single diagnostic change."""

import argparse
import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# The RSP timing flag selects load history and early-sum operand selection.
# The CPU, VI, DMA and RSP issue schedules retain their original configuration.
INIT = "    let mut n64 = N64::power_on(rom, power_on);"
HISTORY = INIT + "\n    n64.rsp.pipeline_timing = true;"

DUMP = "    let (steps_run, halt_reason) = execute(&mut n64, max_cycles, field);"
GEOMETRY = (
    DUMP
    + """
    n64.vi.h_start ^= 1;
    n64.vi.v_start ^= 8;
    n64.vi.y_scale ^= 1024;
    n64.vi.field ^= 1;"""
)
BYPASS = DUMP + "\n    n64.vi.ctrl |= 0x200;"

DIVIDER = """        let period = vi_cycles_per_halfline(self.v_sync) as u64;
        let total = (self.cycle_accum as u64).wrapping_add(cycles as u64);"""
# Keep the same nominal field length. Accumulator units become fractions
# of a half-line, denominator VI_NTSC_FRAME_CYCLES, from power-on onward.
FRACTION = """        let period = VI_NTSC_FRAME_CYCLES as u64;
        let elapsed = (cycles as u64).wrapping_mul(limit as u64);
        let total = (self.cycle_accum as u64).wrapping_add(elapsed);"""


def stage(dest, kind, checkout):
    before = "rsp.pipeline_timing = power_on.pipeline_timing;"
    if (checkout / "crates/n64/src/lib.rt").read_text().count(before) != 1:
        raise ValueError("expected pre-startup N64 initialization from b1ce5af")
    ignore = shutil.ignore_patterns("target", ".git", "__pycache__")
    for tree in ("crates", "tools/rom_runner"):
        shutil.copytree(checkout / tree, dest / tree, ignore=ignore)
    if kind == "history":
        path, before, after = dest / "tools/rom_runner/src/main.rt", INIT, HISTORY
    elif kind in {"geometry", "bypass"}:
        path = dest / "tools/rom_runner/src/main.rt"
        before = DUMP
        after = GEOMETRY if kind == "geometry" else BYPASS
    elif kind == "fraction":
        path, before, after = dest / "crates/vi_ai/src/vi.rt", DIVIDER, FRACTION
    elif kind == "baseline":
        return
    else:
        raise ValueError("unknown diagnostic")
    text = path.read_text()
    if text.count(before) != 1:
        raise ValueError("unexpected source, refusing to stage")
    path.write_text(text.replace(before, after))


def build(kind, output, checkout):
    with tempfile.TemporaryDirectory() as d:
        dest = Path(d)
        stage(dest, kind, checkout)
        runner = dest / "tools/rom_runner"
        subprocess.run(["cargo-rattle", "build", "--release"], cwd=runner, check=True)
        source = runner / "target/release/rom_runner"
        with output.open("xb") as out:
            out.write(source.read_bytes())
        output.chmod(0o700)
        print(kind, hashlib.sha256(output.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "kind", choices=["baseline", "history", "fraction", "geometry", "bypass"]
    )
    parser.add_argument("output", type=Path)
    parser.add_argument("--source", type=Path, default=ROOT)
    args = parser.parse_args()
    build(args.kind, args.output, args.source)
