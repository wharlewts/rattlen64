"""Private libdragon packaging for next_drain. No device or registry access."""
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from audit_pair import digest, require
import check_drain as code
import drain_ip2 as probe
from physical import STAGE1, STAGE2, boot

NAMES = (probe.GROUP, probe.GROUP + "-silent")
IMAGES = {
    NAMES[0]: "789613d929a7617e5cc08ffc83ed93b3e19e1c742fc95fdb0a2e625130038f71",
    NAMES[1]: "9148e31151aac1fa11c18175f649bc5adbc2f7b9f34f34655bfb2552bb447374",
}
PAYLOADS = {
    NAMES[0]: (21840, "15fb49294e9b9cadf9fd92ead28b489880bedb69c5ffaedfbd7951a772237f2e"),
    NAMES[1]: (18428, "d93cbc0e651c75edd62439c5ce3529f65f7fb1841f0f41dccb542e8050461b79"),
}
LICENSE = "88d9b4eb60579c191ec391ca04c16130572d7eedc4a86daa58bf28c6e14c9bcd"


def cases():
    masks = {"mask_" + k: "0xffffffff" for k in ("expected", "observed", "aux", "detail")}
    cmd = 'python3 -B tests/hw_probes/drain_qualification.py audit "$BUNDLE" "$N1" "$N2" "$N3" "$S1" "$S2" "$S3"'
    return [dict(id=cid, index=i, name=f"{probe.GROUP}::{cid}.{i}", seed=cid*100+i,
                 inputs={"row": i}, mode="discovery", expected_spec="measurement only",
                 aux_field="observed", detail_field="reserved (zero)", replay_cmd=cmd, **masks)
            for cid, i in probe.KEYS]


def check_payload(name, payload):
    size, sha = PAYLOADS[name]
    require(len(payload) == size, "wrong driver size")
    start = code.BASE - boot.ENTRY_POINT
    require(payload[start:start+len(code.KERNEL)] == code.KERNEL, "wrong measured words")
    normal = name == NAMES[0]
    call = 0x8000568c if normal else 0x80004bbc
    require(struct.unpack_from(">2I", payload, call-boot.ENTRY_POINT) == (0x0c0001a4, 0x27a40018),
            "wrong probe call or delay slot")
    cp = 0x80004a30 if normal else 0x800049f8
    words = ((0x8c820014, 0x14400003, 0, 0x03e00008, 0, 0x080010b6, 0x24050001)
             if normal else (0x03e00008, 0))
    require(struct.unpack_from(f">{len(words)}I", payload, cp-boot.ENTRY_POINT) == words,
            "wrong checkpoint driver")
    require(digest(payload) == sha, "observer payload changed")


def check_image(name, rom):
    require(len(rom) == 0x101000, "wrong image size")
    require(digest(rom[64:4096]) == STAGE1 and digest(rom[4096:0x1900]) == STAGE2,
            "wrong libdragon stages")
    size, sha = PAYLOADS[name]
    check_payload(name, rom[0x1960:0x1960+size])
    boot.check_payload_envelope(rom, size, sha)
    require(digest(rom) == IMAGES[name], "complete image changed")


def manifest():
    profiles = {}
    for name, (size, sha) in PAYLOADS.items():
        profiles[name] = dict(address=code.BASE, words=len(code.KERNEL)//4,
                              kernel_sha256=digest(code.KERNEL), payload_sha256=sha,
                              payload_size=size, payload_rom_offset="0x00001960",
                              rom_sha256=IMAGES[name], rom_size=0x101000)
    return dict(schema=1, discovery=True, profiles=profiles, stage1=STAGE1, stage2=STAGE2,
                license_sha256=LICENSE)


def load(bundle):
    def same(path, expected):
        require(probe.canonical(probe.read_report(path)) == probe.canonical(expected),
                f"changed {path.name}")
    same(bundle / "bundle_manifest.json", manifest())
    images = []
    for name in NAMES:
        same(bundle / (name + ".json"), cases())
        image = (bundle / (name + ".z64")).read_bytes()
        check_image(name, image)
        images.append(image)
    return images


def package(source, work, name, out):
    payload = (work / (name + ".bin")).read_bytes()
    code.check_image((work / (name + ".dis")).read_text(), bytes(4096) + payload)
    check_payload(name, payload)
    staged = work / "staged.bin"
    staged.write_bytes(source["stage2_prefix_bytes"] + boot.build_minimal_elf32(payload))
    rom = out / (name + ".z64")
    subprocess.run([sys.executable, boot.MKZ64_PY, "--ipl3", source["rom_path"],
                    "--payload", staged, "--output", rom, "--title", "RN64 " + name],
                   timeout=120, check=True, stdout=sys.stderr)
    boot.verify_built_rom(rom, payload, source)
    check_image(name, rom.read_bytes())
    (out / (name + ".json")).write_bytes(probe.canonical(cases()) + b"\n")


def build(reference, license_file, out):
    source = boot.verify_libdragon_source(reference.resolve(), license_file.resolve())
    require(source["ipl3_stage1_sha256"] == STAGE1 and source["stage2_prefix_sha256"] == STAGE2
            and source["license_sha256"] == LICENSE, "unexpected libdragon source")
    require(not out.resolve().is_relative_to(probe.HERE.parents[1]), "keep images outside checkout")
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        targets = [work / (name + suffix) for name in NAMES for suffix in (".dis", ".bin")]
        subprocess.run(["make", "-s", "OBSERVE=", "-C", probe.HERE, "BUILD_DIR=" + tmp, *targets],
                       timeout=120, check=True, stdout=sys.stderr)
        for name in NAMES:
            package(source, work, name, out)
    (out / "bundle_manifest.json").write_bytes(probe.canonical(manifest()) + b"\n")
    load(out)
    return manifest()
