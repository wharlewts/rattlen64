"""Run a ROM-free write/interrupt control on a local N64_MiSTer checkout."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import tempfile

# https://github.com/MiSTer-devel/N64_MiSTer/tree/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl
INPUTS = {
    "export.vhd": "ecaa078420836a9c1233a849df54d63fdf9f5185c413d931e72734df748a440f",
    "cpu_TLB_data.vhd": "1a0a668babec824bd176427f18f17d920de4657a3f36942f0f563e572845c951",
    "cpu_TLB_instr.vhd": "95bb796ef1e397e24d4279511df102e3e2c134840532119942fcd775146faa72",
    "cpu_cop0.vhd": "243b9a62e7b1c5c58cf9210a4ceddb3494b3b6b2a6cf78e2c1c68fc73130479e",
    "RamMLAB.vhd": "93f4c5981e6a9134788c907c14ffa12f01696587fafbe5b0ff45d4e0995634d7",
}


def connections(source, *, boot_count=False):
    drive = dict(clk93="clk", ce="'1'", executeNew="'1'", reset="rst", SS_reset="sr",
                 DISABLE_BOOTCOUNT="'0'" if boot_count else "'1'", irqTrigger="irq", writeEnable="we",
                 regIndex="idx", writeValue="val", cop0_export="regs")
    pins = []
    for name, mode, kind in re.findall(r"^\s*(\w+)\s*:\s+(in|out)\s+(\w+)",
                                       source.split("end entity")[0], re.M):
        default = "open" if mode == "out" else ("'0'" if kind == "std_logic" else "(others => '0')")
        pins.append(name + " => " + drive.get(name, default))
    return ",\n".join(pins)


def check(log):
    rows = [line.split("ROW ", 1)[1] for line in log.splitlines() if "ROW " in line]
    if len(rows) != 86:
        raise ValueError("expected 86 enabled rising edges")
    # Compare the first post-write equality and the interrupt request while
    # writing Count, on release and on Compare acknowledgement.
    expected = {
        15: "0 0 00000000 00000000 '0' '0'",
        16: "0 0 00000000 00000000 '1' '1'",
        20: "9 100 00000064 00000000 '1' '0'",
        21: "0 0 00000064 00000000 '1' '1'",
        22: "11 0 00000064 00000000 '0' '0'",
    }
    for edge, value in expected.items():
        if rows[edge-1] != value:
            raise ValueError(f"unexpected edge {edge}: {rows[edge-1]}")
    for start, first in [(28, None), (38, 1), (48, 2), (59, None), (70, None), (81, 1)]:
        for gap, row in enumerate(rows[start-1:start+5]):
            bit = "'1'" if first is not None and gap >= first else "'0'"
            if row.split()[-2:] != [bit, bit]:
                raise ValueError(f"unexpected IP7 or IRQ at edge {start + gap}")
    return rows


def check_boot_count(normal, calibrated):
    """Only the first Count write may set the boot calibration nibble."""
    if len(normal) != 86 or len(calibrated) != len(normal):
        raise ValueError("incomplete paired Count experiment")
    for edge, (before, after) in enumerate(zip(normal, calibrated), 1):
        expected = before.split()
        if len(expected) != 6:
            raise ValueError(f"malformed baseline at edge {edge}")
        if 5 <= edge <= 11:
            # The hidden divider occupies bit zero, so internal [24:21]
            # maps to [23:20] of the exported Count register.
            base = 100 if edge <= 9 else 101
            if expected[2] != f"{base:08X}":
                raise ValueError(f"unexpected baseline Count at edge {edge}")
            expected[2] = f"{base | 0x00F00000:08X}"
        if expected != after.split():
            raise ValueError(f"unexpected calibration response at edge {edge}")


def run(root, ghdl, work, *, boot_count=False):
    for name, digest in INPUTS.items():
        data = (root / "rtl" / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"unexpected source for {name}")
        (work / name).write_bytes(data)
    # Only the unused vendor RAM is replaced. No TLB requests in this bench.
    ram = (work / "RamMLAB.vhd").read_text()
    interface = ram[ram.index("entity RamMLAB"):ram.index("architecture rtl")]
    (work / "stub.vhd").write_text("library ieee; use ieee.std_logic_1164.all;\n" + interface +
        "architecture stub of RamMLAB is begin q <= (others => '0'); end;\n")
    bench = Path(__file__).with_name("cop0_probe.vhd.in").read_text()
    pins = connections((work / "cpu_cop0.vhd").read_text(), boot_count=boot_count)
    (work / "tb.vhd").write_text(bench.replace("@PINS@", pins))
    flags = ["--std=08", "-frelaxed"]
    subprocess.run([ghdl, "-a", *flags, "--work=mem", "stub.vhd"], cwd=work, check=True)
    files = [name for name in INPUTS if name != "RamMLAB.vhd"]
    subprocess.run([ghdl, "-a", *flags, *files, "tb.vhd"], cwd=work, check=True)
    result = subprocess.run([ghdl, "-r", *flags, "tb", "--ieee-asserts=disable-at-0", "--assert-level=warning"],
                            cwd=work, check=True, text=True, stdout=subprocess.PIPE)
    return check(result.stdout)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--ghdl", default="ghdl")
    parser.add_argument("--compare-boot-count", action="store_true",
                        help="repeat with first-write calibration enabled and check all 86 pairs")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        rows = run(args.checkout, args.ghdl, Path(tmp))
    if args.compare_boot_count:
        with tempfile.TemporaryDirectory() as tmp:
            calibrated = run(args.checkout, args.ghdl, Path(tmp), boot_count=True)
        check_boot_count(rows, calibrated)
    for i, row in enumerate(rows, 1):
        print(i, row)
        if args.compare_boot_count:
            print("calibrated", i, calibrated[i-1])
