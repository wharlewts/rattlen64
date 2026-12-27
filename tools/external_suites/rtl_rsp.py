"""Check reserved-op operand timing in an external N64_MiSTer checkout."""
import argparse
import hashlib
import itertools
import re
from pathlib import Path
import subprocess
import tempfile

# https://github.com/MiSTer-devel/N64_MiSTer/tree/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl
INPUTS = {
    "functions.vhd": "594c0eccea30cba908ac212e391264346668175afcb95d072d0f21ca1da76ba2",
    "RSP_package.vhd": "8a95f74d96dea56cef209905ebd75bc149c3062b94103ac7379e76f00a4cc31d",
    "RSP_divtable.vhd": "e3441a6b691459e520519a07801f14da605726ae39d0fdcf63cd8a7f09ef7ece",
    "RSP_divsqrt.vhd": "2676bf2f8594b151932b34314abd7ae064e5b0b1950a7412766afd7371c47be8",
    "RSP_vector.vhd": "6270780d5ca99e08fb6895829f4d85d4c756a9897152af714845847be7b1610e",
    "RSP_core.vhd": "8c4ead84d347d0ff1b01986271a2a2098344354abc241ccc69794c231b6c3e22",
    "RamMLAB.vhd": "93f4c5981e6a9134788c907c14ffa12f01696587fafbe5b0ff45d4e0995634d7",
}
OPS = (0x1C, 0x1E, 0x1F, 0x3C, 0x3D, 0x3E, 0x3F)

# Clocked write and asynchronous read. This is a deterministic behavioral
# assumption for the vendor RAM, not a timing simulation of the FPGA.
MODEL = """
library ieee;
use ieee.numeric_std.all;
architecture sim of RamMLAB is
 type mem_t is array (0 to 2**widthad-1) of std_logic_vector(width-1 downto 0);
 signal mem:mem_t := (others=>(others=>'0'));
begin
 process(inclock) begin
  if rising_edge(inclock) and wren='1' then
   mem(to_integer(unsigned(wraddress)))<=data;
  end if;
 end process;
 q<=mem(to_integer(unsigned(rdaddress)));
end;
"""


def compile_probe(root, work, ghdl):
    for name, sha in INPUTS.items():
        data = (root / "rtl" / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != sha:
            raise ValueError(f"unexpected RTL source {name}")
        (work / name).write_bytes(data)
    ram = (work / "RamMLAB.vhd").read_text()
    interface = ram[ram.index("entity RamMLAB"):ram.index("architecture rtl")]
    (work / "mem.vhd").write_text("library ieee; use ieee.std_logic_1164.all;\n" + interface + MODEL)
    flags = ["--std=08", "-frelaxed"]
    subprocess.run([ghdl, "-a", *flags, "--work=mem", "mem.vhd"], cwd=work, check=True)
    files = [name for name in INPUTS if name != "RamMLAB.vhd"]
    bench = Path(__file__).resolve().with_name("rsp_probe.vhd")
    subprocess.run([ghdl, "-a", *flags, *files, bench], cwd=work, check=True)
    return [ghdl, "-r", *flags, "bench"]


def expected(op, dest, gap, early):
    a = [4+i for i in range(8)]
    b = [32+i for i in range(8)]
    low = [0xAFFD]*8
    regs = {1: a, 2: b, 3: [0x5555]*8}
    if op != 0x3F:
        delay = early and op in (0x1C, 0x1E, 0x1F)
        low = [(1 if delay and gap == 0 else x) + (8 if delay and gap < 2 else y)
               for x, y in zip(a, b)]
        regs[dest] = [0]*8
    regs.update({10: [0xFFFF]*8, 11: [0xFFFE]*8, 12: low})
    return {reg: "".join(f"{x:04X}" for x in lanes) for reg, lanes in regs.items()}


def observed(log, restart=False, paired=False):
    paused = False
    rows = {}
    halted = False
    for line in log.splitlines():
        if "assertion warning" in line:
            # Uninitialized signals in this revision during reset and fetch.
            if not re.search(r"@(3|27|33)ns:.*NUMERIC_STD.*metavalue", line):
                raise ValueError(f"unexpected simulation warning: {line}")
        if line.endswith(": PAUSE"):
            seed = {} if paired else {7: "0009"*8, 8: "0008"*8}
            if not restart or paused or halted or rows != seed:
                raise ValueError("unexpected pre-break state")
            paused = True
        if line.endswith(": HALT"):
            if halted:
                raise ValueError("duplicate break")
            halted = True
        if "STORE " in line:
            addr, mask, value = line.split("STORE ")[1].split()
            key = int(addr, 16)
            if halted or key in rows or mask != "FFFF" or not re.fullmatch("[0-9A-F]{32}", value):
                raise ValueError("invalid vector store")
            rows[key] = value
    keys = {7, 8, 1, 3, 10, 11, 12} if restart else {1, 2, 3, 10, 11, 12}
    if paired:
        keys = set(range(6, 12))
    if paused != restart or not halted or set(rows) != keys:
        raise ValueError("incomplete RSP program")
    return rows


def simulate(cmd, work, args, restart=False, paired=False):
    flags = ["--ieee-asserts=disable-at-0", "--assert-level=error"]
    log = subprocess.run(cmd + args + flags, cwd=work, check=True, text=True,
                         stdout=subprocess.PIPE, timeout=30).stdout
    return observed(log, restart, paired)


def resumed(op):
    # SQV records V0 before VSAR reuses it. VNULL keeps the prior low slice.
    source = expected(op, 3, 0, False)
    return {7: "0009"*8, 8: "0008"*8, 1: source[2],
            3: source[1] if op == 0x3F else "0000"*8,
            10: "0000"*8, 11: "0000"*8, 12: "0009"*8 if op == 0x3F else source[12]}


def run(root, work, ghdl):
    cmd = compile_probe(root, work, ghdl)
    counts = [0, 0]
    for op, gap, dest, mul in itertools.product(OPS, range(5), (1, 2, 3), (6, 11)):
        args = [f"-gop={op}", f"-ggap={gap}", f"-gdest={dest}", f"-gmul={mul}"]
        rows = simulate(cmd, work, args)
        immediate = expected(op, dest, gap, False)
        delayed = expected(op, dest, gap, True)
        counts[0] += rows == immediate
        counts[1] += rows == delayed
        print(f"{op:02X}", gap, dest, mul, *(rows[k] for k in sorted(rows)))
    print("Matches out of 210, immediate and two-slot", *counts)
    if counts != [210, 174]:
        raise ValueError("reserved-op behavior changed, inspect the schedule output")
    for op, gap in itertools.product(OPS, range(5)):
        args = [f"-gop={op}", f"-ggap={gap}", "-grestart=true"]
        rows = simulate(cmd, work, args, restart=True)
        print("restart", f"{op:02X}", gap, *(rows[k] for k in sorted(rows)))
        if rows != resumed(op):
            raise ValueError(f"unexpected restart result for {op:02X} at gap {gap}")
    print("Restart controls matched 35/35")
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--ghdl", default="ghdl")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        run(args.checkout, Path(tmp), args.ghdl)
