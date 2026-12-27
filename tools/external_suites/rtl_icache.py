"""Exercise tag invalidation on the pinned MiSTer I-cache in isolation."""

import argparse
import hashlib
import subprocess
import tempfile
from pathlib import Path

import rtl_rsp

# https://github.com/MiSTer-devel/N64_MiSTer/tree/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl
INPUTS = {
    "cpu_instrcache.vhd": "fa22d9a3d991c7e77c083546f4e58c99de4e18cfee224381c9cb65b669114d30",
    "dpram.vhd": "7ec2c12a5899eac1f77433338a9dff8713cfd7ff0fda0d8c516675f47977aeb1",
    "RamMLAB.vhd": rtl_rsp.INPUTS["RamMLAB.vhd"],
    "functions.vhd": rtl_rsp.INPUTS["functions.vhd"],
}


def check(output):
    rows = [line.split("TAG ", 1)[1] for line in output.splitlines() if "TAG " in line]
    if rows != [
        "16 80000B60 '1'",
        "16 80000B40 '0'",
        "16 80004B40 '0'",
        "0 80004B40 '0'",
    ]:
        raise ValueError(f"unexpected tag observations {rows}")
    return rows


def run(checkout, ghdl, work):
    for name, digest in INPUTS.items():
        data = (checkout / "rtl" / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"unexpected RTL input {name}")
        (work / name).write_bytes(data)
    header = "library ieee; use ieee.std_logic_1164.all;\n"
    tags = (work / "RamMLAB.vhd").read_text()
    interface = tags[tags.index("entity RamMLAB") : tags.index("architecture rtl")]
    (work / "tags.vhd").write_text(header + interface + rtl_rsp.MODEL)
    data_ram = (work / "dpram.vhd").read_text()
    interface = data_ram[
        data_ram.index("entity dpram_dif is") : data_ram.index(
            "ARCHITECTURE SYN OF dpram_dif IS"
        )
    ]
    (work / "data.vhd").write_text(
        header
        + interface
        + "architecture stub of dpram_dif is begin q_a <= (others=>'0'); q_b <= (others=>'0'); end;\n"
    )
    flags = ["--std=08", "-frelaxed"]
    bench = Path(__file__).resolve().with_name("icache_probe.vhd")
    subprocess.run([ghdl, "-a", *flags, "--work=mem", "tags.vhd"], cwd=work, check=True)
    subprocess.run(
        [ghdl, "-a", *flags, "functions.vhd", "data.vhd", "cpu_instrcache.vhd", bench],
        cwd=work,
        check=True,
    )
    result = subprocess.run(
        [
            ghdl,
            "-r",
            *flags,
            "bench",
            "--ieee-asserts=disable-at-0",
            "--assert-level=warning",
        ],
        cwd=work,
        text=True,
        capture_output=True,
        timeout=30,
        check=True,
    )
    return check(result.stdout)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--ghdl", default="ghdl")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for row in run(args.checkout, args.ghdl, Path(tmp)):
            print(row)
