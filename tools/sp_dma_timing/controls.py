"""Build a stage and run its positive and negative synthetic controls."""
import argparse
from pathlib import Path
import subprocess

from stage import copy, edit, stage

# Each isolated mutation targets one intended invariant. Validate that the
# expected check actually ran and failed. Compiler failures are test errors.
CONTROLS = {
    "now": ("if !n.sp_trial.deferred {", "if true {", "fifo"),
    "queue": ("n.bus.sp.dma_full = 1;", "n.bus.sp.dma_full = 0;", "fifo"),
    "edge": ("if !rsp_ops::rcp_edge(n.cycles) { return; }", "if false { return; }", "edge"),
    "addr": ("n.bus.sp.mem_addr = req.mem;", "n.bus.sp.mem_addr = next_mem;", "fifo"),
    "irq": ("n.sp_trial.completed = n.sp_trial.completed.wrapping_add(1);",
            "n.sp_trial.completed = n.sp_trial.completed.wrapping_add(1);\n    n.bus.mi.intr |= 1;",
            "edge"),
}


def run(path, failure=None):
    subprocess.run(["cargo-rattle", "build", "--release"], cwd=path, check=True)
    result = subprocess.run([path / "target/release/nemu64_runner"], capture_output=True,
                            text=True, timeout=30)
    print(path.name, result.stdout.strip(), flush=True)
    if failure is None:
        required = "off=true mmio=true fifo=true edge=true overflow=true lengths=true"
        if result.returncode != 0 or result.stdout.strip() != required:
            raise RuntimeError("positive control failed")
    elif result.returncode != 1 or f"{failure}=false" not in result.stdout.split():
        raise RuntimeError(f"undetected or invalid mutation {path.name}")


def test(directory):
    stage(directory, ["off"])
    tools = directory / "tools"
    run(tools / "selftest")
    for name, (before, after, signal) in CONTROLS.items():
        model = tools / ("mutant_" + name)
        smoke = tools / ("test_" + name)
        copy(tools / "experiment_n64", model)
        copy(tools / "selftest", smoke)
        edit(model / "src/sp_timing.rt", [(before, after)])
        edit(smoke / "Rattle.json", [("../experiment_n64", "../" + model.name)])
        run(smoke, signal)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fresh_directory", type=Path)
    test(parser.parse_args().fresh_directory.resolve())
