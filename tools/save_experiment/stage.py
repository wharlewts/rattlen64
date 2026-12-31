"""Generate a disposable opt-in device in the traced C1 source closure."""
from pathlib import Path
import json
import shutil
import sys

from tools.save_trace.stage import edit, stage as trace

HERE = Path(__file__).resolve().parent


def bus(src):
    lib = src / "lib.rt"
    shutil.copyfile(HERE / "flash.rt", src / "flash.rt")
    for anchor, extra in (("pub mod regs;", "\npub mod flash;"),
                          ("    pub sram: Vec<u8>,", "\n    pub flash: flash::Flash,"),
                          ("            sram: vec![0xFFu8; CART_SRAM_SIZE],",
                           "\n            flash: flash::Flash::disconnected(),")):
        edit(lib, anchor, anchor + extra)
    edit(lib, "            self.read_sram_u8(phys)", """            if self.flash.active() {
                self.flash.burst(phys.wrapping_sub(CART_SRAM_START), 0)
            } else { self.read_sram_u8(phys) }""")
    edit(lib, "            self.write_sram_u8(phys, val);", """            if self.flash.active() {
                self.flash.stage_byte(phys.wrapping_sub(CART_SRAM_START), val);
            } else { self.write_sram_u8(phys, val); }""")
    for width in (16, 32):
        anchor = f"        let b0 = self.read_u8(phys) as u{width};"
        edit(lib, anchor, """        if phys >= CART_SRAM_START && phys <= CART_SRAM_END && self.flash.active() {
            let start = phys.wrapping_sub(CART_SRAM_START);
            let mut value = 0uWIDTH;
            for i in 0u32..COUNT {
                value = (value << 8) | (self.flash.burst(start, i) as uWIDTH);
            }
            return value;
        }
""".replace("WIDTH", str(width)).replace("COUNT", str(width // 8)) + anchor)
    anchor = "        if phys == ISV_WRITE_LEN {"
    edit(lib, anchor, """        if phys == 0x0801_0000 && self.flash.active() {
            self.flash.command(val);
            return;
        }
""" + anchor)


def dma(pi):
    anchor = "        let off = cart_addr.wrapping_sub(CART_SRAM_START) as usize;"
    edit(pi, anchor, """        if bus.flash.active() {
            let base = bus.pi.cart_addr & 0xFFFF_FFFE;
            let index = cart_addr.wrapping_sub(base);
            return bus.flash.burst(base.wrapping_sub(CART_SRAM_START), index);
        }
""" + anchor)
    anchor = "    if cart >= CART_SRAM_START && cart <= CART_SRAM_END {"
    edit(pi, anchor, """    if cart >= CART_SRAM_START && cart <= CART_SRAM_END && bus.flash.active() {
        for i in 0u32..even_len {
            let src = dram.wrapping_add(i) as usize;
            let addr = cart.wrapping_add(i);
            if src < bus.rdram.len() && addr <= CART_SRAM_END {
                let value = bus.rdram[src];
                bus.flash.stage_byte(addr.wrapping_sub(CART_SRAM_START), value);
            }
        }
    } else if cart >= CART_SRAM_START && cart <= CART_SRAM_END {""")


def runner(root):
    manifest = root / "Rattle.json"
    config = json.loads(manifest.read_text())
    config["crates"]["rom_runner"]["deps"].append("rattlen64_rcp_dma")
    manifest.write_text(json.dumps(config, indent=2) + "\n")
    src = root / "src"
    shutil.copyfile(HERE / "controls.rt", src / "controls.rt")
    main = src / "main.rt"
    edit(main, "mod c1;", "mod c1;\nmod controls;")
    edit(main, '    if args[1] == "--c1" {', """    if args[1] == "--save-controls" {
        if args.len() == 3 { controls::run(&args[2]); }
        return;
    }
    if args[1] == "--c1" || args[1] == "--mx29l1100" {""")
    anchor = "    execute(&mut n, &pads, limit);"
    edit(src / "c1.rt", anchor, """    if args[1] == "--mx29l1100" {
        n.bus.flash.connect();
        println!("EXPERIMENT MX29L1100 untimed");
    }
""" + anchor)


def stage(out):
    trace(out)
    bus(out / "crates/bus/src")
    dma(out / "crates/rcp_dma/src/pi.rt")
    runner(out / "tools/rom_runner")


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
