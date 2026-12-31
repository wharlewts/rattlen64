"""Install read-only timing observations into an isolated list_trace copy."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "list_trace"))
from instrument import instrument, insert


def change(file, old, new):
    source = file.read_text()
    if source.count(old) != 1:
        raise ValueError(f"unexpected diagnostic anchor {old}")
    file.write_text(source.replace(old, new))


def stage_order(out):
    instrument(out)
    lib = out / "crates/n64/src/lib.rt"
    mem = lib.with_name("mem.rt")
    insert(lib, "pub struct N64 {", "\n    pub window: u32,\n    pub samples: u32,")
    insert(lib, "            watch_cpu: false,", "\n            window: 0,\n            samples: 0,")
    insert(lib, "        if self.watch_cpu {", """
            self.watch(40, self.cycles as u32, self.cop0.count);
""")
    change(lib, "        if self.watch_cpu {", """
        let reg = (word >> 11) & 31;
        let timer = word >> 26 == 16 && ((word >> 21) & 31) < 8 && (reg == 9 || reg == 11);
        if timer && self.samples < 64 {
            self.window = 300;
            self.samples = self.samples.wrapping_add(1);
        }
        self.watch_cpu = self.window > 0;
        if self.watch_cpu { self.window = self.window.wrapping_sub(1); }
        if self.watch_cpu || timer {""")
    insert(lib, "        exec_word(self, word, cur_pc, was_ds);", """
        if timer {
            self.watch(41, self.cop0.count, self.cop0.compare);
            self.watch(42, self.cpu.read_gpr((word >> 16) & 31) as u32, self.cop0.cause);
        }""")
    for i in range(32, 36):
        change(mem, f"if n64.watch_cpu {{ n64.watch({i},", f"""if n64.watch_cpu
        || (phys >= 0x0011_2319 && phys < 0x0011_2328)
        || (phys >= 0x0036_70E9 && phys < 0x0036_70F8)
        || (phys >= 0x003B_0549 && phys < 0x003B_0558)
        || (phys >= 0x003C_7619 && phys < 0x003C_7628) {{ n64.watch({i},""")
    main = out / "tools/boot_trace/src/main.rt"
    prefix = main.read_text().split("fn snapshot(")[0]
    main.write_text(prefix + (HERE / "order.rt").read_text())


if __name__ == "__main__":
    stage_order(Path(sys.argv[1]))
