"""Offline VI position crossover. Exchange exact linked payloads between boot layouts."""
from argparse import ArgumentParser
import json
from pathlib import Path
import struct
import sys
import tempfile

from audit_pair import digest, require
import mkz64
from physical import STAGE1, STAGE2, boot
from vipos import BAND, STUDIES, contrast, summarize
import vipos_qualification as qa
import vipos_qualification_images as images
from vipos_qualification_images import canonical, pair, private, read
from viwidth_study import trial

STUB = "stub-observer"
ELF = "elf-plain"
KINDS = (STUB, ELF)


def exchange(kind, stub, elf, payload):
    if kind == STUB:
        rom = bytearray(stub)
        start = 0x1000
    else:
        require(kind == ELF, "unknown crossover")
        rom = bytearray(elf)
        start = 0x1900
        payload = boot.build_minimal_elf32(payload)
    require(start + len(payload) < mkz64.SENTINEL_OFFSET, "payload exceeds envelope")
    rom[start:mkz64.SENTINEL_OFFSET] = payload.ljust(mkz64.SENTINEL_OFFSET - start, b"\0")
    struct.pack_into(">II", rom, 16, *mkz64.compute_cic6102_crc(bytes(rom)))
    return bytes(rom)


# Original raw payload length/hash, original stub image, stub-observer and elf-plain.
STUB_STAGE = 'b3b1ecfb14f61ccc42d0c77cc0942c47a4c6ac479ac307cfa7c7207ace4c745a'
PINS = {'next_vipos160': (8880,
                   '55e13bfb009179bf1a15b61325212fd6e6bc2ec11f8193a671cf6566327c6d59',
                   'c0f3b98953432d0a09f6966db6f6c7b0bd53585f0858d49d60567da2ae328be5',
                   '7a83843de0684c331bb232c1c4be33abe971f6ce99ea1e21e83ac696f865da77',
                   'c48ca67f8311b7ab17cc51149c80dd1a63cdcdda6803a1fd6962d309bb30bdd7'),
 'next_vipos160-silent': (8800,
                          '969506ea97954f00ba9a1bdf1738b7d7db9f6ac07fa99bf34c4486f4914c064e',
                          '02846ff770900d59c4bab09b2a8d2743006fd9f3755ef4c1e5420d1b0240a69b',
                          'e8386dfe4d00cadfe52d05d0ee0e72962dd47e5d3a8d517842b7040279f283d3',
                          '247046286d477ff7a9bbc46392fb7d0fbcd581222e7f176ba063abc7e3a1b6a6'),
 'next_vipos240': (8880,
                   '890ce0148ade8f64cd22f0c85afb14580b3976c89d71c15c785d7437962ec954',
                   '0df295ec49987fcf8795352d5990afea72f73088224ca0c7dfebfe7600e90d47',
                   'd3536845193361c9eb6e8fa30cfc624d44f2d6dc0b32c1742a88beeb9d141dca',
                   'b24d989a29fd0a64298ecdff5cd902ca2c46b880f4c68ac1537fea7852934926'),
 'next_vipos240-silent': (8800,
                          'e401897b131489c5ac325ff39e20bd0e29d9b252e03e91b60e5a0845909ce213',
                          '90073616bcd61ccbdd236d39a4e0f20cbee6d382e761296fe42a80932ec94774',
                          '9abe7e91acb5cdd1d1c3973fa07d116db46aff9831974ba5c9d02af27c6e64b4',
                          'e403f759d9fa4821cab5e8458a009c932f8e21d33699b10f024863e1c628c2b3')}


def pins(kind, name):
    require(kind in KINDS and name in PINS, "unknown crossover profile")
    size, sha = (images.PINS if kind == STUB else PINS)[name][:2]
    return size, sha, PINS[name][3 if kind == STUB else 4]


def check_plain(study, name, payload):
    require(name in pair(study) and len(payload) == PINS[name][0], "wrong plain payload")
    kernel = images.check.kernel(study.name)
    off = images.check.BASE - boot.ENTRY_POINT
    require(payload[off:off+len(kernel)] == kernel, "wrong plain kernel")
    main = 0x80002260 if name.endswith("-silent") else 0x800022B0
    entry = main - boot.ENTRY_POINT
    require(struct.unpack_from(">II", payload, 0x254) == (0x0C000000 | (main >> 2 & 0x3FFFFFF), 0),
            "wrong boot call")
    require(struct.unpack_from(">3I", payload, entry+0x70) == (0x3C020080, 0x1202002F, 0),
            "wrong memory gate")
    require(struct.unpack_from(">6I", payload, entry+0x84) == (
        0x2413000A, 0x24170008, 0x241E0012, 0x00168880, 0x27A20018, 0x26B40000 | study.base),
        "changed discovery keys")
    require(struct.unpack_from(">II", payload, entry+0x134) == (0x0C0001A8, 0x27A40018),
            "wrong kernel call")
    require(digest(payload) == PINS[name][1], "changed plain driver")


def check_image(kind, study, name, rom):
    size, sha, image_sha = pins(kind, name)
    require(name in pair(study) and len(rom) == mkz64.ROM_TOTAL_SIZE, "wrong image")
    if kind == STUB:
        require(digest(rom[64:4096]) == STUB_STAGE, "wrong stub")
        images.check_payload(study, name, rom[0x1000:0x1000+size])
    else:
        require(digest(rom[64:4096]) == STAGE1 and digest(rom[4096:0x1900]) == STAGE2,
                "wrong ELF loader")
        boot.check_payload_envelope(rom, size, sha)
        check_plain(study, name, rom[0x1960:0x1960+size])
    require(digest(rom) == image_sha, "changed complete crossover image")


def manifest(kind):
    profiles = {}
    for study in STUDIES.values():
        kernel = images.check.kernel(study.name)
        for name in pair(study):
            size, sha, image = pins(kind, name)
            profiles[name] = dict(rom_sha256=image, payload_size=size, payload_sha256=sha,
                                  payload_rom_offset=4096 if kind == STUB else 0x1960,
                                  kernel_sha256=digest(kernel), address=images.check.BASE, words=len(kernel)//4)
    return dict(schema=1, discovery=True, offline=True, crossover=kind, profiles=profiles,
                stage1=STUB_STAGE if kind == STUB else STAGE1, stage2=None if kind == STUB else STAGE2)


def cases(kind, study):
    rows = images.cases(study)
    for row in rows:
        row["replay_cmd"] = row["replay_cmd"].replace("vipos_qualification.py", "vipos_cross.py " + kind)
    return rows


def load(kind, bundle):
    require(canonical(read(bundle / "bundle_manifest.json")) == canonical(manifest(kind)),
            "wrong crossover manifest")
    result = {}
    for study in STUDIES.values():
        for name in pair(study):
            require(canonical(read(bundle / (name+".json"))) == canonical(cases(kind, study)),
                    "wrong discovery cases")
            rom = (bundle / (name+".z64")).read_bytes()
            check_image(kind, study, name, rom)
            result[name] = rom
    return result


def build(stubs, elf160, elf240, out):
    private(out)
    for kind in KINDS:
        private(out / kind)
    for study, directory in zip(STUDIES.values(), (elf160, elf240), strict=True):
        verified = images.load(study, directory)
        for name in pair(study):
            stub = (stubs / (name+".z64")).read_bytes()
            require(digest(stub) == PINS[name][2], "changed source stub")
            elf = verified[name]
            plain = stub[4096:4096+PINS[name][0]]
            check_plain(study, name, plain)
            observer = elf[0x1960:0x1960+images.PINS[name][0]]
            for kind, payload in ((STUB, observer), (ELF, plain)):
                rom = exchange(kind, stub, elf, payload)
                check_image(kind, study, name, rom)
                (out / kind / (name+".z64")).write_bytes(rom)
                (out / kind / (name+".json")).write_bytes(canonical(cases(kind, study))+b"\n")
    for kind in KINDS:
        (out / kind / "bundle_manifest.json").write_bytes(canonical(manifest(kind))+b"\n")
        load(kind, out / kind)


def legs(kind, study, runner_sha):
    for name, meta in qa.legs(study, runner_sha):
        yield name, dict(meta, rom_sha256=pins(kind, meta["profile"])[2])


def reconstruct(kind, study, out, runner_sha):
    profiles = {"default": {}, "pipeline": {}}
    seen = set()
    failed = False
    for folder, meta in legs(kind, study, runner_sha):
        sample = qa.read_leg(study, out / folder, meta, seen)
        failed |= bool(sample["failures"])
        panel = profiles[meta["mode"]].setdefault(meta["profile"], dict(**meta, samples=[], contrasts=[]))
        panel["samples"].append(sample)
    for panel in profiles["pipeline"].values():
        panel["contrasts"] = contrast(study, panel["samples"])
    outcome = summarize(study, profiles)
    return dict(profiles=profiles, unique_nonces=len(seen), band=BAND,
                outcome="invalid controls" if failed else outcome, unresolved_hardware_cells=4)


def verify(kind, study, out, runner_sha):
    result = reconstruct(kind, study, out, runner_sha)
    require(canonical(result) == canonical(read(out / "summary.json")), "changed crossover summary")
    return result


def model(kind, study, runner, bundle):
    roms = load(kind, bundle)
    runner = runner.resolve(strict=True)
    sha = digest(runner.read_bytes())
    out = Path(tempfile.mkdtemp(prefix=study.group+"-warm-"))
    print(f"Evidence directory {out}", file=sys.stderr, flush=True)
    used = set()
    for folder, meta in legs(kind, study, sha):
        require(digest(runner.read_bytes()) == sha, "changed runner")
        trial(study, roms[meta["profile"]], runner, meta, qa.fresh(used), out / folder)
    result = reconstruct(kind, study, out, sha)
    (out / "summary.json").write_bytes(canonical(result)+b"\n")
    return verify(kind, study, out, sha)


def main():
    cli = ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="kind", required=True)
    cmd = sub.add_parser("build")
    for name in ("stubs", "elf160", "elf240", "out"):
        cmd.add_argument(name, type=Path)
    for kind in KINDS:
        group = sub.add_parser(kind)
        group.add_argument("span", choices=STUDIES)
        actions = group.add_subparsers(dest="action", required=True)
        actions.add_parser("verify-bundle").add_argument("bundle", type=Path)
        cmd = actions.add_parser("model")
        cmd.add_argument("runner", type=Path)
        cmd.add_argument("bundle", type=Path)
        cmd.add_argument("--warm", action="store_true", required=True)
        cmd.add_argument("--repeat", type=int, choices=[3], required=True)
        cmd = actions.add_parser("verify")
        cmd.add_argument("runner", type=Path)
        cmd.add_argument("directory", type=Path)
    args = cli.parse_args()
    if args.kind == "build":
        build(args.stubs, args.elf160, args.elf240, args.out)
        return
    study = STUDIES[args.span]
    if args.action == "model":
        result = model(args.kind, study, args.runner, args.bundle)
    elif args.action == "verify":
        result = verify(args.kind, study, args.directory, digest(args.runner.read_bytes()))
    else:
        load(args.kind, args.bundle)
        result = manifest(args.kind)
    print(json.dumps(result, indent=2))
    raise SystemExit(int(result.get("outcome") == "invalid controls"))


if __name__ == "__main__":
    main()
