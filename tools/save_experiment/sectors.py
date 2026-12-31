"""Second, isolated synthetic build. Preserve the original controls and tree."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

from tools.save_experiment.controls import digest
from tools.save_experiment.stage import HERE, edit, stage


PIN = "a1ef50afa0e3e371470ddda4b268e6765af2eb7129a988fc59a0a27cd60170b6"


def prepare(out):
    stage(out)
    src = out / "tools/rom_runner/src"
    with (src / "controls.rt").open("a") as stream:
        stream.write((HERE / "sectors.rt").read_text())
    anchor = '    if args[1] == "--save-controls" {'
    edit(src / "main.rt", anchor, """    if args[1] == "--sector-controls" {
        if args.len() == 3 { controls::sectors(&args[2]); }
        return;
    }
""" + anchor)


def expected():
    files = {}
    ram = b"".join(bytes([x]) * 128 for x in (1, 2, 3, 4)) + bytes(7680)
    array = bytearray([255]) * 131072
    for page, marker in ((127, 1), (128, 2), (255, 3), (256, 4)):
        array[page * 128:(page + 1) * 128] = bytes([marker]) * 128
    for tag in ("before", "armed", "after"):
        if tag == "after":
            array[16384:32768] = bytes([255]) * 16384
        for name, data in (("ram", ram), ("rom", b"Z" * 128), ("hidden", bytes(4096)),
                           ("flash", bytes(array)), ("sram", b"\xff" * 32768),
                           ("page", b"\xff" * 128)):
            files[f"{tag}.{name}"] = data
    files["stdout"] = b"""PUSH 134217856 128 8 16 128
PUSH 134217856 256 8 16 128
PUSH 134217856 384 8 16 128
PUSH 134217856 512 8 16 128
STATE before 1 0 9175180 0 0
STATE armed 1 2 9175180 0 0
STATE after 1 0 9175180 0 0
DONE
"""
    return files


def verify(out):
    want = expected()
    if digest(want) != PIN or set(p.name for p in out.iterdir()) != set(want):
        raise ValueError("sector control set differs")
    for name, data in want.items():
        if (out / name).read_bytes() != data:
            raise ValueError("sector mismatch in " + name)


def run(binary, out):
    binary = binary.resolve(strict=True)
    identity = sha256(binary.read_bytes()).hexdigest()
    out.mkdir(mode=0o700)
    with (out / "stdout").open("xb") as log:
        subprocess.run([binary, "--sector-controls", out], check=True, stdout=log, timeout=60)
    verify(out)
    if sha256(binary.read_bytes()).hexdigest() != identity:
        raise ValueError("runner changed")
    print(identity, PIN)


if __name__ == "__main__":
    if len(sys.argv) == 2:
        prepare(Path(sys.argv[1]))
    else:
        run(*map(Path, sys.argv[1:]))
