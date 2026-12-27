"""Stage the SP experiment outside the repository. No compiler, ROM, or device IO."""
import argparse
import json
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MODES = {"off": (False, False), "mmio": (True, False), "deferred": (True, True)}


def edit(path, pairs):
    text = path.read_text()
    for anchor, replacement in pairs:
        if text.count(anchor) != 1:
            raise ValueError(f"expected one {anchor!r} in {path}")
        text = text.replace(anchor, replacement)
    path.write_text(text)


def package(path, model=False):
    manifest = path / "Rattle.json"
    data = json.loads(manifest.read_text())
    if model:
        for dep in data["packages"].values():
            dep["path"] = "../../crates/" + Path(dep["path"]).name
    else:
        data["packages"]["rattlen64_n64"]["path"] = "../experiment_n64"
    manifest.write_text(json.dumps(data, indent=2) + "\n")


def copy(source, dest):
    shutil.copytree(source, dest, ignore=shutil.ignore_patterns("target", "__pycache__", ".git"))


def model(tools):
    path = tools / "experiment_n64"
    copy(ROOT / "crates/n64", path)
    package(path, model=True)
    shutil.copy(HERE / "sp_timing.rt", path / "src")
    edit(path / "src/lib.rt", [
        ("mod pipeline;", "mod pipeline;\npub mod sp_timing;"),
        ("pub struct N64 {", "pub struct N64 {\n    pub sp_trial: sp_timing::Experiment,"),
        ("            cycles: 0,", "            sp_trial: sp_timing::Experiment::off(),\n            cycles: 0,"),
        ("    n64.cycles = n64.cycles.wrapping_add(1);",
         "    n64.cycles = n64.cycles.wrapping_add(1);\n    sp_timing::tick(n64);"),
    ])
    edit(path / "src/mem.rt", [
        ("fn sp_dma_cpu_rd(", "pub fn sp_dma_cpu_rd("),
        ("fn sp_dma_cpu_wr(", "pub fn sp_dma_cpu_wr("),
        ("    if aligned == 0x0404_001C {",
         "    crate::sp_timing::on_read(n64, aligned);\n    if aligned == 0x0404_001C {"),
        ("    if crate::ports::pi_write_blocked(n64, aligned) { return; }",
         "    if crate::ports::pi_write_blocked(n64, aligned) { return; }\n"
         "    crate::sp_timing::on_write(n64, aligned);"),
        ("0x0404_0008 => sp_dma_cpu_rd(n64, val),",
         "0x0404_0008 => crate::sp_timing::submit(n64, val, false),"),
        ("0x0404_000C => sp_dma_cpu_wr(n64, val),",
         "0x0404_000C => crate::sp_timing::submit(n64, val, true),"),
    ])


def runner(tools, mode):
    path = tools / mode
    copy(ROOT / "tools/nemu64_runner", path)
    package(path)
    timed, deferred = MODES[mode]
    body = (HERE / "warm.inc").read_text()
    body += f"""    n64.sp_trial.timed_reads = config.pipeline_timing && {str(timed).lower()};
    n64.sp_trial.deferred = config.pipeline_timing && {str(deferred).lower()};
"""
    check = f"""    let t = &n64.sp_trial;
    eprintln!("SP_TRIAL mode={mode} pipeline={{}} submitted={{}} completed={{}} rejected={{}} polls={{}}",
        config.pipeline_timing, t.submitted, t.completed, t.rejected, t.polls);
    if t.rejected != 0 || t.completed != t.submitted {{
        println!("NEMU64_ERROR unsupported_sp_trial");
        return;
    }}
"""
    edit(path / "src/main.rt", [
        ("    let mut steps: usize = 0;", body + "    let mut steps: usize = 0;"),
        ('    println!(\n        "\\nNEMU64_DONE', check + '    println!(\n        "\\nNEMU64_DONE'),
    ])


def stage(destination, modes):
    dest = destination.resolve()
    if dest == ROOT or ROOT in dest.parents:
        raise ValueError("use a fresh directory outside this checkout")
    dest.mkdir(parents=True, exist_ok=False)
    shutil.copy(ROOT / "maraca.toml", dest)
    copy(ROOT / "crates", dest / "crates")
    model(dest / "tools")
    tests = dest / "tools/selftest"
    copy(ROOT / "tools/nemu64_runner", tests)
    package(tests)
    shutil.copy(HERE / "selftest.rt", tests / "src/main.rt")
    for mode in modes:
        runner(dest / "tools", mode)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--mode", action="append", choices=MODES)
    args = parser.parse_args()
    stage(args.directory, args.mode or ["off"])
