"""Exercise isolated Rust bodies from the reviewed revision and current SP DMA."""

import os
import re
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PIN = "7f6bdfdf8f6ec1790ce0113efeaaba558421a093"


def strip_contracts(src):
    src = re.sub(r"(?ms)^ *(?:ensures|requires) \{[^}]*\}\n", "", src)
    return src.replace("#[derive(Drop)]", "") + "\n"


def take(path, *ranges):
    data = (
        subprocess.check_output(
            ["git", "--no-replace-objects", "show", f"{PIN}:crates/{path}.rt"], cwd=HERE
        )
        .decode()
        .splitlines()
    )
    return strip_contracts("\n".join("\n".join(data[i - 1 : j]) for i, j in ranges))


def main():
    src = take("rcp_dma/src/lib", (42, 166))
    src += take("rcp_dma/src/sp", (15, 50), (113, 151))
    current = (HERE.parents[1] / "crates/rcp_dma/src/sp.rt").read_text()
    if "fn include_row(" in current:
        helper = current.index("fn include_row(")
        src += strip_contracts(current[helper : current.index("\n}", helper) + 2])
    start = current.index("pub fn sp_dma_sp_to_rdram(")
    end = current.index("\n}", start) + 2
    src += strip_contracts(current[start:end]).replace(
        "fn sp_dma_sp_to_rdram(", "fn current_dma("
    )
    src += take("cache/src/lib", (154, 158))
    src += take("cache/src/dcache", (13, 23), (32, 57))
    src += take(
        "bits/src/lib", (18, 23), (33, 38), (47, 51), (93, 97), (229, 286), (309, 358)
    )
    src += "impl Cpu {\n" + take("vr4300/src/lib", (75, 104)) + "}\n"
    src += take("vr4300/src/branch", (19, 43), (46, 65))
    src += take("cop0_tlb/src/cop0", (38, 40), (49, 50))
    src += "impl Cop {\n" + take("cop0_tlb/src/cop0", (218, 242), (336, 341)) + "}\n"
    src += take("rsp/src/valu", (12, 29), (167, 209), (236, 273))
    src += take("rcp_dma/src/mi", (40, 45))
    src += take("n64/src/lib", (52, 52), (92, 108))
    src += take("n64/src/cop0_hazards", (70, 76))
    step = take("n64/src/lib", (407, 458))
    with tempfile.TemporaryDirectory() as temp:
        tmp = Path(temp)
        (tmp / "pinned.rs").write_text(src)
        (tmp / "step.txt").write_text(step)
        (tmp / "test.rs").write_bytes((HERE / "test.rs").read_bytes())
        subprocess.run(
            [
                os.environ.get("RUSTC", "rustc"),
                "--edition=2021",
                "--test",
                "-C",
                "overflow-checks=yes",
                "test.rs",
                "-o",
                "test",
            ],
            cwd=tmp,
            check=True,
        )
        subprocess.run([tmp / "test"], check=True)


if __name__ == "__main__":
    main()
