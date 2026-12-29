"""Rebuild five pinned COP1 probes offline using an owner-supplied libdragon image."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ENTRY = 0x80000400
SITE = 0x800006AC
STAGE1 = "29ffcd7b324acc744137796a26014931d746baac48400e2102bb0a4f95fce429"
STAGE2 = "b5802637d2b955a634e15ba1eb77a798f74953553032b245f4bb1c5f640a2d7b"
PROFILES = {
    "cvtwd": ("cvt.w.d", 0x46200124, "9443182b1ce17411e713e6862123bb8e21d41c362af61226430c04e7df505dca"),
    "truncraw": ("trunc.w.d", 0x4620010D, "6271e705364bf98c1e7653b26c10385664ae03a2d28921f5f7a4da3974f5e5ba"),
    "roundraw": ("round.w.d", 0x4620010C, "40d32f75854e71440358518650f643263411854bfb31c87a2077ecf862022f50"),
    "ceilraw": ("ceil.w.d", 0x4620010E, "6a76f846ac8a0ed0d0c5933b38f91b0778e44a7187d1fdd516f3d12324ed0459"),
    "mulraw": ("mul.d", 0x46220102, "f2210ac7d1193b0b5d1e67b9f7243b1b3d6caebb9f07d17a2cef1cd411cf37f8"),
}


def packets(profile):
    offsets = (0, 1, 0xFFFFF, 0x100000, 0x100001, 0x180000, 0x200000, -1)
    for index, offset in enumerate(offsets):
        a, b = 0xC1E0000000000000 + offset, 0xDEADBEEF00000000
        if profile == "mulraw":
            a = 0x8010000000000000 if index < 4 else 0x0010000000000000
            b = 0x3FF0000000000000 - int(index % 4 < 2)
            if index % 2:
                a, b = b, a
        for rm in range(4):
            yield (a >> 32, a & 0xFFFFFFFF, b >> 32, b & 0xFFFFFFFF, 0x01000000 | rm)


def check_payload(profile, payload):
    multiply = profile == "mulraw"
    load = 0xD4820008 if multiply else 0xC4840008
    store = 0xF4A40000 if multiply else 0xE4A40000
    code = struct.pack(">20I", 0x44C6F800, 0, 0, 0xD4800000, load, 0, 0, PROFILES[profile][1],
                       0, 0, store, 0x4448F800, 0, 0, 0xACA80008, 0x44C0F800, 0, 0, 0x03E00008, 0)
    start = SITE - ENTRY - 7 * 4
    if payload.count(code) != 1 or payload[start:start + len(code)] != code:
        raise ValueError(f"{profile} measured instruction sequence changed")
    table = b"".join(struct.pack(">5I", *p) for p in packets(profile))
    if payload.count(table) != 1:
        raise ValueError(f"{profile} input table changed")


def compile_probe(profile, root):
    root.mkdir()
    shutil.copytree(HERE / "common", root / "common")
    for name in ("Makefile", "linker.ld"):
        shutil.copy(HERE / name, root)
    probes = root / "probes"
    probes.mkdir()
    for ext, suffix in (("S", "asm"), ("c", "main")):
        shutil.copy(HERE / "probes" / f"cop1_boundary.{ext}", probes / f"next_test_{suffix}.{ext}")
    (probes / "operation.h").write_text(
        f"#define MULTIPLY {int(profile == 'mulraw')}\n#define OPERATION {PROFILES[profile][0]}\n")
    rows = ["{" + ",".join(map(hex, p)) + "}" for p in packets(profile)]
    (probes / "packets.h").write_text("static const Case cases[]={" + ",".join(rows) + "};\n")
    subprocess.run(["make", "-s", "build/next_test.bin", "build/next_test.dis"], cwd=root, check=True)
    payload = (root / "build/next_test.bin").read_bytes()
    check_payload(profile, payload)
    return payload


def stages(source):
    with source.open("rb") as src:
        data = src.read(0x1900)
    first, second = data[0x40:0x1000], data[0x1000:0x1900]
    if sha256(first).hexdigest() != STAGE1 or sha256(second).hexdigest() != STAGE2:
        raise ValueError("wrong two-stage libdragon boot image")
    return first, second


def wrap(payload):
    """Single executable MIPS ELF32 segment, 16-byte aligned for PI DMA."""
    if not payload or len(payload) > 0x10000 - 0x1960:
        raise ValueError("empty payload or overlap with PI sentinel")
    header = struct.pack(">16sHHIIIIIHHHHHH", b"\x7fELF\x01\x02\x01", 2, 8, 1, ENTRY, 0x40,
                         0, 0x20001101, 52, 32, 1, 0, 0, 0)
    segment = struct.pack(">8I", 1, 0x60, ENTRY, ENTRY, len(payload), len(payload), 7, 16)
    return header.ljust(0x40, b"\0") + segment + payload


def build(source, out):
    first, second = stages(source)
    cases = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        boot = root / "stage1.bin"
        boot.write_bytes(first)
        for profile, (operation, _, expected) in PROFILES.items():
            payload = compile_probe(profile, root / profile)
            staged = root / "payload.bin"
            staged.write_bytes(second + wrap(payload))
            rom = root / (profile + ".z64")
            subprocess.run([sys.executable, HERE / "mkz64.py", "--ipl3", boot,
                            "--payload", staged, "--output", rom, "--title", "RN64 " + profile],
                           check=True, stdout=subprocess.DEVNULL)
            actual = sha256(rom.read_bytes()).hexdigest()
            if actual != expected:
                raise ValueError(f"{profile} ROM changed to {actual}, expected {expected}")
            cases[profile] = dict(operation=operation, site=SITE, sha256=actual,
                                  cases=[dict(id=3200+i, packet=p) for i, p in enumerate(packets(profile))])
        out.mkdir(parents=True, exist_ok=False)
        for profile in PROFILES:
            shutil.copyfile(root / (profile + ".z64"), out / (profile + ".z64"))
        (out / "cases.json").write_text(json.dumps(cases, indent=2) + "\n")
        (out / "SHA256SUMS").write_text("".join(f"{p[2]}  {name}.z64\n" for name, p in PROFILES.items()))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ipl3", type=Path, required=True, help="matching two-stage libdragon .z64")
    ap.add_argument("--out", type=Path, required=True, help="new output directory")
    args = ap.parse_args()
    build(args.ipl3, args.out)
