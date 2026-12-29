"""Package and pin both serialized SI observers without connecting to a device."""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

import advance
from audit_pair import digest, require
from check_advance import BASE, KERNEL, PAIR, check_image as check_link
from physical import HERE, STAGE1, STAGE2, boot

LICENSE = "88d9b4eb60579c191ec391ca04c16130572d7eedc4a86daa58bf28c6e14c9bcd"
IMAGES = {
    PAIR[0]: "4d49886313cfd3c6a25ac67eadde7c4003e12035d450d0bcd0418892113998e6",
    PAIR[1]: "25103411c020aa8eb43d54764c95d6e98711fce8b179c45016093fa7365913fd",
}
PAYLOADS = {
    PAIR[0]: (9776, "1513c4d8fa66ab022a2b1b6173ad26de67c0a1f6a24bdd60c8b35fd1ae1de54f"),
    PAIR[1]: (6368, "230261a93760d250f8ff8364e81c2d473b7d9172a153a41d16dec969469e8ab5"),
}


def canonical(value):
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def read(path):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), "duplicate JSON field")
        return result
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def private(out):
    require(not out.resolve().is_relative_to(HERE.parents[1]), "keep files outside the checkout")
    out.mkdir(mode=0o700, parents=True, exist_ok=False)


def cases():
    masks = {"mask_" + k: "0xffffffff" for k in ("expected", "observed", "aux", "detail")}
    cmd = 'python3 -B tests/hw_probes/advance_qualification.py verify "$PRIVATE_DIR"'
    return [dict(id=cid, index=i, name=f"next_advance::{cid}.{i}", seed=cid*100+i,
                 inputs={"row": i}, mode="discovery", expected_spec="measurement only",
                 aux_field="observed", detail_field="reserved (zero)", replay_cmd=cmd, **masks)
            for cid, i in advance.KEYS]


def check_layout(name, payload):
    """Check the linked SI kernel and driver gates across compiler builds."""
    require(name in PAIR, "unknown SI observer")
    size, _ = PAYLOADS[name]
    require(len(payload) == size, "wrong SI driver size")
    off = BASE - boot.ENTRY_POINT
    require(len(KERNEL) == 668*4 and payload[off:off+len(KERNEL)] == KERNEL,
            "wrong serialized SI instructions")
    main, table = ((0x80002630, 0x2a10) if name == PAIR[0] else (0x80001b60, 0x1cc0))
    require(struct.unpack_from(">II", payload, 0x254) == (0x0c000000 | (main >> 2 & 0x3ffffff), 0),
            "changed boot call or delay slot")
    # Require 8 MiB, check both nonzero challenge halves, JAL and the output pointer delay slot.
    entry = main - boot.ENTRY_POINT
    require(struct.unpack_from(">3I", payload, entry+0x68) == (0x3c020080, 0x12020026, 0x8fa20140),
            "changed memory gate")
    require(struct.unpack_from(">9I", payload, entry+0x108) == (
        0x1040ffdb, 0x3c158000, 0x8fa20144, 0x5040ffd9, 0x26b50000 | table,
        0x0c0001a4, 0x27a40018, 0x1000ffd4, 0x3c158000), "changed nonce gate or SI call")
    require(struct.unpack_from(">7I", payload, table-0x400) == (0, 3, 20, 37, 54, 71, 74),
            "changed discovery boundaries")


def check_payload(name, payload):
    """The recorded physical package also requires exact observer bytes."""
    check_layout(name, payload)
    require(digest(payload) == PAYLOADS[name][1], "wrong linked SI observer")


def check_image(name, image):
    require(name in PAIR and len(image) == 0x101000, "unexpected SI image")
    require(digest(image[64:4096]) == STAGE1 and digest(image[4096:0x1900]) == STAGE2,
            "wrong verified boot stages")
    size, sha = PAYLOADS[name]
    check_payload(name, image[0x1960:0x1960+size])
    boot.check_payload_envelope(image, size, sha)
    require(digest(image) == IMAGES[name], "complete SI image changed")


def manifest():
    profiles = {name: dict(address=BASE, words=len(KERNEL)//4, kernel_sha256=digest(KERNEL),
                           payload_size=size, payload_sha256=sha, payload_rom_offset="0x00001960",
                           rom_size=0x101000, rom_sha256=IMAGES[name])
                for name, (size, sha) in PAYLOADS.items()}
    return dict(schema=1, discovery=True, stage1=STAGE1, stage2=STAGE2,
                license_sha256=LICENSE, profiles=profiles)


def load(bundle):
    require(canonical(read(bundle / "bundle_manifest.json")) == canonical(manifest()),
            "wrong qualification manifest")
    images = {}
    for name in PAIR:
        require(canonical(read(bundle / (name+".json"))) == canonical(cases()), "wrong SI case schema")
        image = (bundle / (name+".z64")).read_bytes()
        check_image(name, image)
        images[name] = image
    return images


def package(name, work, source, out):
    payload = (work / (name+".bin")).read_bytes()
    check_link((work / (name+".dis")).read_text(), bytes(4096)+payload)
    check_payload(name, payload)
    staged = work / "staged.bin"
    staged.write_bytes(source["stage2_prefix_bytes"] + boot.build_minimal_elf32(payload))
    rom = out / (name+".z64")
    subprocess.run([sys.executable, boot.MKZ64_PY, "--ipl3", source["rom_path"],
                    "--payload", staged, "--output", rom, "--title", "RN64 "+name],
                   check=True, stdout=subprocess.DEVNULL, timeout=120)
    boot.verify_built_rom(rom, payload, source)
    check_image(name, rom.read_bytes())
    (out / (name+".json")).write_bytes(canonical(cases())+b"\n")


def build(reference, license_file, out):
    source = boot.verify_libdragon_source(reference.resolve(), license_file.resolve())
    require(source["ipl3_stage1_sha256"] == STAGE1 and source["stage2_prefix_sha256"] == STAGE2
            and source["license_sha256"] == LICENSE, "unexpected boot reference")
    private(out)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        targets = [work / (name+ext) for name in PAIR for ext in (".bin", ".dis")]
        subprocess.run(["make", "-s", "-C", HERE, "BUILD_DIR="+tmp, "OBSERVE=", *targets],
                       check=True, timeout=120, stdout=sys.stderr)
        for name in PAIR:
            package(name, work, source, out)
    (out / "bundle_manifest.json").write_bytes(canonical(manifest())+b"\n")
    load(out)
    return manifest()
