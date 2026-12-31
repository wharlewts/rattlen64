"""Build an isolated diagnostic. Never patch the release crates in place."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "wait_trace"))
from stage import stage, insert


def instrument(out):
    stage(out)
    src = out / "crates/n64/src"
    insert(src / "lib.rt", "        exec_word(self, word, cur_pc, was_ds);", """
        if self.watch_cpu {
            self.watch(30, word, self.cpu.read_gpr(31) as u32);
            self.watch(31, self.cpu.read_gpr((word >> 21) & 31) as u32,
                       self.cpu.read_gpr((word >> 16) & 31) as u32);
        }
""", before=True)
    mem = src / "mem.rt"
    for i, width in enumerate((8, 16, 32, 64)):
        source = mem.read_text()
        start = source.index(f"fn vi_write_u{width}(")
        end = source.index("\n{\n", start) + 2
        extra = f"\n    if n64.watch_cpu {{ n64.watch({32+i}, phys, val as u32); }}"
        if width == 64:
            extra += "\n    if n64.watch_cpu { n64.watch(36, phys, (val >> 32) as u32); }"
        mem.write_text(source[:end] + extra + source[end:])
    main = out / "tools/boot_trace/src/main.rt"
    original = (HERE.parent / "boot_trace/src/main.rt").read_text()
    prefix, trace = original.split("fn trace(")
    suffix = trace.split("n.capture_boot = false;")[1]
    main.write_text(prefix + (HERE / "record.rt").read_text() + suffix)


if __name__ == "__main__":
    instrument(Path(sys.argv[1]))
