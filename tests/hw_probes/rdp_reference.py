#!/usr/bin/env python3
"""Build a console replay of pinned ParaLLEl-RDP cases and a fill-mode control."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import secrets
import struct
import subprocess
import sys
import tempfile
import zlib

from physical import HERE, STAGE1, STAGE2, boot

FIXTURE = HERE.parent.parent / "tools/renderer_diff/upstream-fill.json"
SILICON = HERE.parent.parent / "docs/validation/parallel-rdp-fill-silicon.json"
PROFILE = "next_rdp_reference-silent"
NAMES = ("rect", "triangle", "control")


def command_header():
    cases = json.loads(FIXTURE.read_text())["cases"]
    arrays = {}
    for name, suite in (("rect", "fill-rect"), ("triangle", "fill-16")):
        case = next(c for c in cases if c["suite"] == suite and c["iteration"] == 0)
        commands = list(struct.iter_unpack(">II", bytes.fromhex(case["commands"])))
        if commands[0] != (0x3F10013F, 0):
            raise ValueError("expected the original 320-wide RGBA16 color image at address zero")
        commands[0] = (commands[0][0], 0x200000)
        if name == "rect":
            commands.insert(0, (0x2F000000, 0))
        arrays[name] = commands
    arrays["control"] = [(0x2F300000, 0), *arrays["rect"][1:]]
    lines = []
    for name, commands in arrays.items():
        lines.append(f"static const uint32_t {name}[] = {{")
        lines.extend(f"    0x{high:08x}u, 0x{low:08x}u," for high, low in commands)
        lines.append("};")
    return "\n".join(lines) + "\n"


def cases():
    for i, name in enumerate(NAMES):
        for index, observation in enumerate(("sync", "framebuffer")):
            yield dict(id=5700 + i, index=index, name=f"rdp_reference::{name}_{observation}",
                       mode="discovery", seed=5700 + i, inputs={"suite": name},
                       aux_field=("sync_full", "hash")[index],
                       detail_field=("dpc_current", "nonzero_and_sentinel")[index],
                       **{f"mask_{field}": "0xffffffff" for field in ("expected", "observed", "aux", "detail")})


def build(reference, license_file, output):
    source = boot.verify_libdragon_source(reference, license_file)
    if (source["ipl3_stage1_sha256"], source["stage2_prefix_sha256"]) != (STAGE1, STAGE2):
        raise ValueError("unexpected libdragon version")
    output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="rdp-reference-") as temp:
        directory = Path(temp)
        (directory / "commands.h").write_text(command_header())
        binary = directory / (PROFILE + ".bin")
        subprocess.run(["make", "-C", HERE, "-f", "Makefile", "-f", "Makefile.rdp_reference",
                        f"BUILD_DIR={directory}", binary], check=True)
        payload = binary.read_bytes()
        staged = directory / "staged.bin"
        staged.write_bytes(source["stage2_prefix_bytes"] + boot.build_minimal_elf32(payload))
        rom = output / (PROFILE + ".z64")
        subprocess.run([sys.executable, boot.MKZ64_PY, "--ipl3", source["rom_path"],
                        "--payload", staged, "--output", rom, "--title", "RN64 RDP REFERENCE"],
                       check=True)
        profile = boot.verify_built_rom(rom, payload, source)
    (output / "cases.json").write_text(json.dumps(list(cases()), indent=2) + "\n")
    report = dict(schema=1, discovery=True, stage1=STAGE1, stage2=STAGE2,
                  profiles={PROFILE: profile}, license_sha256=source["license_sha256"])
    (output / "bundle_manifest.json").write_text(json.dumps(report, indent=2) + "\n")


def model(runner, rom):
    golden = json.loads(SILICON.read_text())
    image = rom.read_bytes()
    if sha256(image).hexdigest() != golden["rom_sha256"]:
        raise ValueError("ROM differs from the sealed console probe")
    with tempfile.TemporaryDirectory(prefix="rdp-reference-replay-") as temp:
        boot_image = Path(temp) / "boot.z64"
        for timing in ([], ["--pipeline"]):
            nonce = secrets.randbits(64) or 1
            with boot_image.open("wb") as f:
                f.write(image)
                f.seek(0x03F00FC0)
                f.write(nonce.to_bytes(8, "big"))
            output = subprocess.check_output([runner, boot_image, "20000000", *timing],
                                             text=True, timeout=120)
            lines = output.splitlines()
            block = bytes.fromhex("".join(line[5:] for line in lines if line.startswith("N64P ")))
            count = len(golden["records"])
            if (len(block) != 56 + 40 * count or block[-8:-4] != b"END!"
                or zlib.crc32(block[:-4]) != int.from_bytes(block[-4:], "big")
                or not lines[-1].startswith("NEMU64_DONE reason=emux_exit ")
                or output.startswith("RATTLEN64_PIPELINE enabled\n") != bool(timing)):
                raise ValueError("incomplete or corrupt guest replay")
            header = struct.unpack_from(">3IQ7I", block)
            if header != (0x4E363450, 1, len(block), nonce, 0, golden["memory_bytes"],
                          count, 0, count + 1, 0, 0):
                raise ValueError("unexpected boot state or result header")
            for i, record in enumerate(golden["records"]):
                row = struct.unpack_from(">8IQ", block, 48 + 40 * i)
                expected = (record["seq"], record["id"], record["index"], 0, 0, 0,
                            record["aux"], record["detail"], nonce)
                if row != expected:
                    raise ValueError(f"console mismatch for {record['name']}: {row[6:8]} != {expected[6:8]}")
            print(f"{'PClock' if timing else 'Default'} matched {count}/{count} console observations")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    build_args = actions.add_parser("build", help="package the probe using a verified libdragon boot image")
    build_args.add_argument("reference", type=Path)
    build_args.add_argument("license", type=Path)
    build_args.add_argument("output", type=Path)
    model_args = actions.add_parser("model", help="compare guest replay against the sealed console observations")
    model_args.add_argument("runner", type=Path)
    model_args.add_argument("rom", type=Path)
    args = parser.parse_args()
    if args.action == "build":
        build(args.reference, args.license, args.output)
    else:
        model(args.runner.resolve(), args.rom)
