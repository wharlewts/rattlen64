"""Instrument a private copy of C1. No ROM, save or input files are copied."""
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def edit(path, anchor, replacement):
    source = path.read_text()
    if source.count(anchor) != 1:
        raise ValueError(f"changed observation site in {path.name}: {anchor!r}")
    path.write_text(source.replace(anchor, replacement))


def observe(src):
    lib, mem = src / "lib.rt", src / "mem.rt"
    edit(lib, "pub struct N64 {", """pub struct N64 {
    pub save_log: Vec<u32>,
    pub save_word: u32,
    pub save_phys: u32,
    pub save_rs: u64,
    pub save_rt: u64,""")
    edit(lib, "            decoded_word: 0,", """            decoded_word: 0,
            save_log: Vec::new(), save_word: 0, save_phys: 0, save_rs: 0, save_rt: 0,""")
    edit(lib, "                    self.bus.read_u32(p)\n", """                    let value = self.bus.read_u32(p);
                    self.save_access(p, 4, value, 2);
                    value
""")
    call = "        exec_word(self, word, cur_pc, was_ds);"
    edit(lib, call, """        self.save_word = word;
        self.save_rs = self.cpu.read_gpr((word >> 21) & 31);
        self.save_rt = self.cpu.read_gpr((word >> 16) & 31);
""" + call)
    with lib.open("a") as out:
        out.write("""
impl N64 {
    pub fn save_access(&mut self, p: u32, width: u32, value: u32, kind: u32)
        ensures { self.new.cpu ≡ self.old.cpu × self.new.bus ≡ self.old.bus }
    {
        if p >= 0x08000000 && p < 0x10000000 {
            self.save_log.push(kind);
            self.save_log.push(p);
            self.save_log.push(width);
            self.save_log.push(value);
        }
    }
}
""")
    edit(mem, "            (true, t)\n", "            n64.save_phys = t.phys;\n            (true, t)\n")
    for width in (1, 2, 4):
        read = f"\n        n64.bus.read_u{width*8}(phys)\n"
        write = f"\n        n64.bus.write_u{width*8}(phys, val);\n"
        edit(mem, read, f"""
        let value = n64.bus.read_u{width*8}(phys);
        n64.save_access(phys, {width}, value as u32, 0);
        value
""")
        edit(mem, write, f"\n        n64.save_access(phys, {width}, val as u32, 1);" + write)
    ports = src / "ports.rt"
    anchor = "    n64.pi_dma_count = n64.pi_dma_count.wrapping_add(1);"
    edit(ports, anchor, """    n64.save_log.push(3);
    n64.save_log.push(val);
    n64.save_log.push(to_ram as u32);
    n64.save_log.push(0);
""" + anchor)


def stage(out):
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("destination must be outside the repository")
    out.mkdir(mode=0o700)
    for origin in (ROOT / "crates", ROOT / "tools/rom_runner"):
        for path in sorted(origin.rglob("*")):
            if not path.is_file() or path.is_symlink() or "target" in path.parts:
                continue
            if path.suffix not in {".rt", ".antt"} and path.name not in {"Rattle.json", "maraca.toml"}:
                continue
            dest = out / path.relative_to(ROOT)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dest)
    observe(out / "crates/n64/src")
    host = out / "tools/rom_runner/src/c1.rt"
    edit(host, "struct Monitor {", "struct Monitor {\n    watch_until: u64,")
    edit(host, "    let mut m = Monitor {", "    let mut m = Monitor {\n        watch_until: 0,")
    edit(host, "    n.step();\n", (HERE / "step.rt").read_text())


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
