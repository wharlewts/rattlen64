"""Run one timing mode in a fresh private folder. Never install modified inputs."""

import argparse
import hashlib
import subprocess
import tempfile
from pathlib import Path

from decode import H, W, inputs
from rdram_control import CONTROL, LIMIT


def command(name, image, binaries, out, pipeline):
    runner = "base" if name in ("base", "xor") else "trace"
    options = ["--" + name] if name in ("before", "after") else []
    cmd = [
        binaries / runner,
        image,
        str(LIMIT),
        out / (name + ".rgba"),
        str(W),
        str(H),
        *options,
        "--vi-filter",
    ]
    if pipeline:
        cmd.append("--pipeline")
    with (out / (name + ".log")).open("xb") as log:
        subprocess.run(cmd, stdout=log, timeout=450, check=True)


def run(folder, binaries, out, pipeline):
    inputs(folder)
    out.mkdir()
    image = folder / "RDRAMTest.N64"
    with tempfile.TemporaryDirectory() as tmp:
        data = bytearray(image.read_bytes())
        if data[0x1354:0x1358] != bytes.fromhex("02128027"):
            raise ValueError("missing NOR")
        data[0x1357] ^= 1
        if hashlib.sha256(data).hexdigest() != CONTROL:
            raise ValueError("control digest mismatch")
        control = Path(tmp) / "xor.z64"
        control.write_bytes(data)
        command("xor", control, binaries, out, pipeline)
    for variant in ("base", "trace", "before", "after"):
        command(variant, image, binaries, out, pipeline)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("binaries", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--pipeline", action="store_true")
    opts = parser.parse_args()
    run(opts.folder, opts.binaries.resolve(), opts.out, opts.pipeline)
