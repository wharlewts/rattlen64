"""Pin the position pair built with the libdragon loader and VI checkpoint."""
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from advance_qualification_images import LICENSE, canonical, private, read
from audit_pair import digest, require
import check_vipos as check
from physical import HERE, STAGE1, STAGE2, boot
from viwidth_transport import cases as geometry_cases

# Each entry pins payload length, payload digest and entire pre-challenge image.
PINS = {
    "next_vipos160": (
        8608, "e2ed74404321ea2ebf3365a56e68a905565686239852182f5f2b734d4c61e744",
        "aa1200b33429811196430c9ac05afc0f5ad7a566f8b411c8f6337e6ccf42a200"),
    "next_vipos160-silent": (
        8512, "95d9a19fc9bc7f958661a4d26f31ea66d7e539c576319bdfceeef2eba50a6afd",
        "7a91dd7005953322ea194467d618a705a490f8c4a252ad77aa82bdfffdb91120"),
    "next_vipos240": (
        8608, "73590c4d2b5f688cb88a8f8c0230a5040f9b4a77e0cb05b1daab1b6d4558556b",
        "20162810792f7a411ccfba4d1887bf49dacca0cbe6236806271a516072c6fe64"),
    "next_vipos240-silent": (
        8512, "853116751e0f38d3feb5d18183fff2f02fc20b7cad18bb983bf9c09063931d61",
        "e93f9962a1b7ce5151f109d9ad9245fda6562c2a00b4490880d54af06af80725"),
}


def pair(study):
    return (study.group, study.group + "-silent")


def cases(study):
    rows = geometry_cases(study)
    cmd = f'python3 -B tests/hw_probes/vipos_qualification.py {study.name} model "$RUNNER" "$BUNDLE" --warm --repeat 3'
    for row in rows:
        row["replay_cmd"] = cmd
    return rows


def check_layout(study, name, payload):
    require(name in pair(study), "wrong observer or span")
    require(len(payload) >= 0x254 + 8, "missing boot call")
    kernel = check.kernel(study.name)
    offset = check.BASE - boot.ENTRY_POINT
    require(payload[offset:offset + len(kernel)] == kernel, "wrong position instruction words")
    main = 0x80002140 if name.endswith("-silent") else 0x800021A0
    require(struct.unpack_from(">II", payload, 0x254) == (0x0C000000 | (main >> 2 & 0x3FFFFFF), 0),
            "changed boot call")
    entry = main - boot.ENTRY_POINT
    require(len(payload) >= entry + 0x13C, "truncated driver")
    require(struct.unpack_from(">3I", payload, entry + 0x70) == (0x3C020080, 0x1202002F, 0),
            "wrong 8 MiB gate")
    require(struct.unpack_from(">6I", payload, entry + 0x84) == (
        0x2413000A, 0x24170008, 0x241E0012, 0x00168880, 0x27A20018, 0x26B40000 | study.base),
        "changed discovery layout")
    require(struct.unpack_from(">II", payload, entry + 0x134) == (0x0C0001A8, 0x27A40018),
            "changed VI call or delay slot")


def check_payload(study, name, payload):
    check_layout(study, name, payload)
    require(len(payload) == PINS[name][0], "wrong driver size")
    require(digest(payload) == PINS[name][1], "changed position payload")


def check_image(study, name, rom):
    require(name in pair(study) and len(rom) == 0x101000, "invalid position image")
    size, sha, image_sha = PINS[name]
    require(digest(rom[64:4096]) == STAGE1 and digest(rom[4096:0x1900]) == STAGE2,
            "unexpected boot stages")
    check_payload(study, name, rom[0x1960:0x1960 + size])
    boot.check_payload_envelope(rom, size, sha)
    require(digest(rom) == image_sha, "changed complete position image")


def manifest(study):
    kernel = check.kernel(study.name)
    profiles = {}
    for name in pair(study):
        size, sha, image_sha = PINS[name]
        profiles[name] = dict(address=check.BASE, words=len(kernel)//4, kernel_sha256=digest(kernel),
                              payload_size=size, payload_sha256=sha, payload_rom_offset="0x00001960",
                              rom_size=0x101000, rom_sha256=image_sha)
    return dict(schema=1, discovery=True, stage1=STAGE1, stage2=STAGE2,
                license_sha256=LICENSE, profiles=profiles)


def load(study, bundle):
    require(canonical(read(bundle / "bundle_manifest.json")) == canonical(manifest(study)),
            "wrong position manifest")
    images = {}
    for name in pair(study):
        require(canonical(read(bundle / (name + ".json"))) == canonical(cases(study)),
                "wrong position case inventory")
        rom = (bundle / (name + ".z64")).read_bytes()
        check_image(study, name, rom)
        images[name] = rom
    return images


def package(study, name, work, out, source):
    payload = (work / (name + ".bin")).read_bytes()
    disassembly = (work / (name + ".dis")).read_text()
    check.check_image(study.name, disassembly, bytes(4096) + payload)
    check_payload(study, name, payload)
    staged = work / "staged.bin"
    staged.write_bytes(source["stage2_prefix_bytes"] + boot.build_minimal_elf32(payload))
    rom = out / (name + ".z64")
    subprocess.run([sys.executable, boot.MKZ64_PY, "--ipl3", source["rom_path"], "--payload", staged,
                    "--output", rom, "--title", "RN64 " + name], check=True, timeout=120,
                   stdout=subprocess.DEVNULL)
    boot.verify_built_rom(rom, payload, source)
    check_image(study, name, rom.read_bytes())
    (out / (name + ".json")).write_bytes(canonical(cases(study)) + b"\n")


def build(study, reference, license_file, out):
    source = boot.verify_libdragon_source(reference.resolve(), license_file.resolve())
    require(source["ipl3_stage1_sha256"] == STAGE1 and source["stage2_prefix_sha256"] == STAGE2
            and source["license_sha256"] == LICENSE, "unrecognized boot reference")
    private(out)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        targets = [work / (name + ext) for name in pair(study) for ext in (".bin", ".dis")]
        subprocess.run(["make", "-s", "-C", HERE, "-f", "Makefile", "-f", "Makefile.vipos",
                        "OBSERVE=-DN64P_OBSERVE", "BUILD_DIR=" + tmp, *targets],
                       check=True, timeout=120, stdout=sys.stderr)
        for name in pair(study):
            package(study, name, work, out, source)
    (out / "bundle_manifest.json").write_bytes(canonical(manifest(study)) + b"\n")
    load(study, out)
    return manifest(study)
