"""Frozen independent literal memory expectations for controls.rt."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys


FREEZE = "b7666062ef396f62ef5edf2c1d5f72bfad650fffa9b5c77e7e5fbfed924a98d1"


def expected():
    base = 0x08000000
    ready = 0x008C008C
    erased = bytes([255]) * 128
    pattern = bytes(range(128))
    rom = bytes(range(128, 256))
    ram = bytearray(pattern + bytes([165]) * 8064)
    sram = bytearray(erased * 256)
    flash = bytearray()
    page = bytearray()
    lines = ["EEPROM 512"]
    files = {}

    def state(tag, mode, word, pending=0):
        lines.append(f"STATE {tag} {mode} {pending} {word} 0 0")
        for name, payload in (("ram", ram), ("hidden", bytes(4096)), ("rom", rom),
                              ("sram", sram), ("flash", flash), ("page", page)):
            files[f"{tag}.{name}"] = bytes(payload)

    def push(end_cart, end_ram, count):
        lines.append(f"PUSH {base+end_cart} {end_ram} 8 16 {count}")

    def pull(cart, dram, payload, blocks=1):
        size = len(payload)
        end = dram + size
        lines.append(f"PULL {cart+size} {end} 8 16 {dram} {end} {size} {blocks}")
        ram[dram:end] = payload

    sram[:4] = bytes.fromhex("12345678")
    sram[-4:] = pattern[:4]
    push(32772, 8, 8)
    pull(base + 32764, 512, pattern[:4] + bytes(4))
    pull(0x10000004, 528, rom[4:12])
    state("legacy", 0, 0x12345678)
    flash.extend(erased * 1024)
    page.extend(erased)
    push(128, 128, 128)
    pull(base, 544, erased[:8])
    state("cold", 0, 0xFFFFFFFF)
    state("single", 1, ready)
    pull(base, 560, bytes.fromhex("008c") * 4)
    state("double", 1, ready)
    pull(base, 576, bytes.fromhex("1111800100c2001e") * 2)
    pull(0x10000078, 592, rom[-8:] + bytes(8))
    state("id", 2, 0x11118001)
    push(128, 128, 128)
    page[:] = pattern
    state("buffer", 3, 0)
    flash[:128] = pattern
    page[:] = erased
    state("first", 1, ready)
    push(130, 8, 4)
    flash[-128:] = bytes.fromhex("0203") + erased[:124] + bytes.fromhex("0001")
    state("last", 1, ready)
    lines.append(f"CPU {0x04050607} {0x0809} {0xffff0001}")
    pull(base + 2, 2040, pattern[4:20], 2)
    pull(base + 65472, 3072, flash[-128:])
    pull(base + 65536, 3200, bytes(8))
    pull(base, 3328, pattern + erased, 2)
    state("array", 0, 0x00010203)
    push(128, 256, 128)
    flash[:128] = bytes(x & 0xA5 for x in pattern)
    state("again", 1, ready)
    state("setup", 1, ready, 1)
    flash[:16384] = erased * 128
    state("sector", 1, ready)
    flash[:] = erased * 1024
    state("chip", 1, ready)
    lines.append("EEPROM 2048")
    state("fresh", 0, 0xFFFFFFFF)
    lines.append("DONE")
    files["stdout"] = ("\n".join(lines) + "\n").encode("ascii")
    return files


def digest(files):
    h = sha256()
    for name, data in sorted(files.items()):
        h.update(name.encode("ascii") + b"\0" + sha256(data).digest())
    return h.hexdigest()


def verify(out):
    want = expected()
    if digest(want) != FREEZE:
        raise ValueError("control expectations changed")
    if set(p.name for p in out.iterdir()) != set(want):
        raise ValueError("missing or additional control outputs")
    for name, data in want.items():
        actual = (out / name).read_bytes()
        if actual != data:
            offset = next((i for i, (x, y) in enumerate(zip(actual, data)) if x != y),
                          min(len(actual), len(data)))
            raise ValueError(f"unexpected {name} byte at {offset}")
    return digest(want)


def run(binary, out):
    run_resolved(binary.resolve(strict=True), out)


def run_resolved(binary, out):
    if not binary.is_absolute():
        raise ValueError("expected an absolute runner path")
    identity = sha256(binary.read_bytes()).hexdigest()
    out.mkdir(mode=0o700)
    with (out / "stdout").open("xb") as log:
        subprocess.run([binary, "--save-controls", out], stdout=log, check=True, timeout=60)
    if sha256(binary.read_bytes()).hexdigest() != identity:
        raise ValueError("runner changed")
    print(identity, verify(out))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
