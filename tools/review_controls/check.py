"""Run arithmetic controls against isolated bodies from the historical revision."""

import os
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PIN = "6eccff94c1b37f515559ee6f6ebb6d7b349fdf51"


def extract(path, first, last):
    data = subprocess.check_output(
        ["git", "--no-replace-objects", "show", f"{PIN}:crates/{path}.rt"], cwd=HERE
    )
    lines = data.decode().splitlines()[first - 1 : last]
    return "\n".join(s for s in lines if not s.strip().startswith("ensures {")) + "\n"


def main():
    code = extract("bits/src/lib", 26, 183)
    code += extract("rcp_dma/src/sp", 13, 33)
    code += extract("rsp/src/valu", 12, 29)
    code += extract("rsp/src/valu", 137, 209)
    code += extract("rsp/src/valu", 236, 316)
    code += extract("cop0_tlb/src/exception", 120, 125)
    code += extract("cop0_tlb/src/exception", 132, 140)
    code += extract("bus/src/lib", 24, 26)
    code += extract("bus/src/lib", 43, 50)
    code += extract("cache/src/lib", 129, 154)
    code += extract("cache/src/lib", 157, 180)
    code += extract("rcp_dma/src/pi", 20, 39)
    code += extract("rcp_dma/src/pi", 53, 95)
    code += extract("rdp/src/opcodes", 50, 112)
    code += "pub struct Cpu { gpr: [u64; 32] }\nimpl Cpu {\n"
    code += extract("vr4300/src/lib", 75, 90)
    code += """fn raise_exception(&mut self, _: u32, _: u64, _: bool) {
        panic!("unexpected exception for ADDIU")
    }
}
"""
    code += extract("vr4300/src/alu", 14, 54)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        (path / "pinned.rs").write_text(code)
        (path / "check.rs").write_bytes((HERE / "check.rs").read_bytes())
        exe = path / "checks"
        subprocess.run(
            [
                os.environ.get("RUSTC", "rustc"),
                "--edition=2021",
                "--test",
                "-C",
                "overflow-checks=yes",
                "check.rs",
                "-o",
                exe,
            ],
            cwd=tmp,
            check=True,
        )
        subprocess.run([exe], check=True)


if __name__ == "__main__":
    main()
