"""Extend the disposable boot runner. Leave its source and receipts alone."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "boot_trace"))
from prepare import insert, prepare


def stage(out):
    prepare(out)
    src = out / "crates/n64/src"
    lib, mem = src / "lib.rt", src / "mem.rt"
    insert(lib, "pub struct N64 {", "\n    pub watch_cpu: bool,")
    insert(lib, "            capture_boot: false,", "\n            watch_cpu: false,")
    with lib.open("a") as stream:
        stream.write("""
impl N64 {
    pub fn watch(&mut self, tag: u32, a: u32, b: u32)
        ensures { self.new.bus ≡ self.old.bus × self.new.cpu ≡ self.old.cpu }
    {
        self.trace_word(tag);
        self.trace_word(self.boot_step);
        self.trace_word(self.boot_pc);
        self.trace_word(a);
        self.trace_word(b);
    }
}
""")
    insert(mem, "if p == 0x002F_E1C0 { n64.boot_event(11, p, v); }",
           "\n            if n64.watch_cpu { n64.watch(11, p, v); }")
    insert(mem, "    if !t.cached && exec_uncached_special_store(n64, op, p, val) {",
           "    if n64.watch_cpu && op == 0x2B { n64.watch(13, p, val as u32); }\n",
           before=True)
    main = out / "tools/boot_trace/src/main.rt"
    prefix = main.read_text().split("fn trace(")[0]
    insert_at = "    if off < pads.len() {"
    if prefix.count(insert_at) != 1:
        raise ValueError("unexpected controller path")
    prefix = prefix.replace("m: &mut Monitor)", "m: &mut Monitor, start: bool)")
    prefix = prefix.replace(insert_at, """    if start {
        n.set_controller_pad(0, 0x1000_0000);
    } else if off < pads.len() {""")
    main.write_text(prefix + (HERE / "trace.rt").read_text())


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
