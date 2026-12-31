"""Add diagnostics to an isolated copy of the ordinary C1 host only."""
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def stage(out):
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("use a fresh directory outside the repository")
    out.mkdir(mode=0o700)
    for name in ("crates", "tools/rom_runner"):
        for file in (ROOT / name).rglob("*"):
            rel = file.relative_to(ROOT)
            if file.suffix not in {".rt", ".antt"} and file.name not in {"Rattle.json", "maraca.toml"}:
                continue
            if file.is_file() and not file.is_symlink() and "target" not in rel.parts:
                dest = out / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(file, dest)
    host = out / "tools/rom_runner/src/c1.rt"
    text = host.read_text()
    for anchor, replacement in [
        ("    let mut m = Monitor {", """    let mut l = Late {
        sp: 0, dp: 0, sync: 0, pi: 0, si: 0, p1: 0, start: 0,
        loops: 0, target: 0, same: 0, longest: 0, site: 0,
    };
    let mut m = Monitor {"""),
        ("    if polls != n.controller_poll_count && p1_reply(n) {", """    if polls != n.controller_poll_count { packets(n); }
    if polls != n.controller_poll_count && p1_reply(n) {"""),
        ("            step(n, &mut m, pads.len() / 4);",
         "            late_step(n, &mut m, &mut l, pads.len() / 4);"),
        ("        if n.vi_intr_count != vi &&", """        late_window(n, &m, &mut l);
        if n.vi_intr_count != vi &&"""),
    ]:
        if text.count(anchor) != 1:
            raise ValueError("unexpected C1 host source")
        text = text.replace(anchor, replacement)
    host.write_text(text + "\n" + (HERE / "observe.rt").read_text())


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
